import ast
import dateparser
import json
import datetime
import math
from dateutil import relativedelta
import copy

VERBOSE = False
MODULES = {}
IDENTIFIER_FIELD = None
IDENTIFIER = None
INDEX_STACK = []
INDEXED_DATA = None
CURRENT_LINE = ""
OUTPUT_FILE = ""
DATE_FORMAT = None


class MappingError(Exception):
    """Base class for ETL exceptions

    Args:
        value: message to output
        field_level: specify how detailed the message will be (1-3)
    """
    def __init__(self, value, field_level=3):
        self.value = value
        self.level = field_level

    def __str__(self):
        with open(f"{OUTPUT_FILE}_indexed.json", "w") as f:
            json.dump(INDEXED_DATA, f, indent=4)
        if self.level == 1:
            return repr(f"{self.value}")
        elif self.level == 2:
            return repr(f"Check the values for {IDENTIFIER}: {self.value}")
        elif self.level == 3:
            return repr(f"Check the values for {IDENTIFIER} in {IDENTIFIER_FIELD}: {self.value}")


def _validate_date_format(date_str, date_format):
    """Ensure input date matches the date format in the manifest.
    
    Args:
        date_str: A string with a date
        date_format: A string with a dateparser date format ("DMY", "YMD", etc.)
        
    Raises:
        MappingError if date_str doesn't match the date format.
    """
    format_strs = {
        "DMY": ["%d-%m-%y", "%d-%m-%Y", "%d/%m/%y", "%d/%m/%Y", "%Y"],
        "MDY": ["%m-%d-%y", "%m-%d-%Y", "%m/%d/%y", "%m/%d/%Y", "%Y"],
        "YDM": ["%y-%d-%m", "%Y-%d-%m", "%y/%d/%m", "%Y/%d/%m", "%Y"],
        "MYD": ["%m-%y-%d", "%m-%Y-%d", "%m/%y/%d", "%m/%Y/%d", 
                "%m-%y", "%m-%Y", "%m/%y", "%m/%Y", "%Y"],
        "YMD": ["%y-%m-%d", "%Y-%m-%d", "%y/%m/%d", "%Y/%m/%d", 
                "%y-%m", "%Y-%m", "%y/%m", "%Y/%m", "%Y"],
    }
    format_success = False
    for d_f in format_strs[date_format]:
        try:
            datetime.datetime.strptime(date_str, d_f)
            format_success = True
            break
        except ValueError:
            continue
    if format_success is False:
        raise MappingError(f"Could not parse date '{date_str}', it doesn't follow the manifest format '{date_format}'", field_level=1)


def _parse_date(date_string):
    """
    Parses any date-like string into YYYY-MM format.

    Args:
        date_string: A string in various date formats

    Returns:
        A string in year, month ISO format: YYYY-MM

    Raises:
        MappingError if dateparser cannot recognise the date format.
    """
    if any(char in "0123456789" for char in date_string):
        try:
            _validate_date_format(date_string, DATE_FORMAT)
            d = dateparser.parse(
                date_string,
                settings={
                    "PREFER_DAY_OF_MONTH": "first", 
                    "PREFER_MONTH_OF_YEAR": "first",
                    "DATE_ORDER": DATE_FORMAT
                },
            )
            return d.strftime("%Y-%m")
        except Exception as e:
            raise MappingError(
                f"error in date({date_string}): {type(e)} {e}", field_level=2
            )
    return date_string


def date(data_values):
    """Format a list of dates to ISO standard YYYY-MM

    Parses a list of strings representing dates into a list of strings with dates in ISO format YYYY-MM.

    Args:
        data_values: a value dict with a list of date-like strings

    Returns:
        a list of dates in YYYY-MM format or None if blank/empty/unparseable
    """
    raw_date = list_val(data_values)
    dates = []
    if raw_date is None:
        return None
    for date in raw_date:
        dates.append(_parse_date(date))
    return dates


def single_date(data_values):
    """Parses a single date to YYYY-MM format.

    Args:
        data_values: a value dict with a date

    Returns:
        a string of the format YYYY-MM, or None if blank/unparseable
    """
    val = single_val(data_values)
    if val is not None:
        return _parse_date(val)
    return None


def earliest_date(data_values):
    """Calculates the earliest date from a set of dates

    Args:
        data_values: A values dict of dates of diagnosis and date_resolution

    Returns:
        A dictionary containing the earliest date (`offset`) as a date object and the provided `date_resolution`
    """
    fields = list(data_values.keys())
    date_resolution = list(data_values[fields[0]].values())[0]
    dates = copy.deepcopy(list(data_values[fields[1]].values())[0])
    earliest = dateparser.parse(str(datetime.date.today()))
    # Ensure dates is a list, not a string, to allow non-indexed, single value entries.
    if type(dates) is not list:
        dates_list = [dates]
    else:
        dates_list = dates
    # If there's a None value, ignore it
    if None in dates_list:
        dates_list = [x for x in dates_list if x is not None]
    if len(dates_list) > 0:
        for date in dates_list:
            _validate_date_format(date, DATE_FORMAT)
            d = dateparser.parse(
                date, 
                settings={
                    "PREFER_DAY_OF_MONTH": "first",
                    "PREFER_MONTH_OF_YEAR": "first",
                    "DATE_ORDER": DATE_FORMAT
                    }
            )
            if d < earliest:
                earliest = d
        #print(f"The calculated earliest date is: {earliest.strftime("%Y-%m-%d")}")
        return {
            "offset": earliest.strftime("%Y-%m-%d"),
            "period": date_resolution
        }
    else:
        return None


def _date_interval(data_values, reference, date_format):
    """Calculates a date interval from a given date.

    Args:
        data_values: a values dict with a date
        reference: date reference to calculate interval
        date_format: date format specified for parsing

    Returns:
        A dictionary with calculated month_interval and optionally a day_interval depending on the specified
        date_resolution.
    """
    endpoint = single_val(data_values)
    try:
        if endpoint is not None and int(endpoint) <= 0:
            return None
    except ValueError:
        pass
    if endpoint is None:
        return None
    offset = datetime.datetime.strptime(reference["offset"], "%Y-%m-%d")
    date = dateparser.parse(
        endpoint, 
        settings={
            "PREFER_DAY_OF_MONTH": "first",
            "PREFER_MONTH_OF_YEAR": "first",
            "DATE_ORDER": date_format,
        }
    )
    _validate_date_format(endpoint, date_format)

    is_neg = False
    if offset is None:
        start = date
        end = date
    elif offset <= date:
        start = offset
        end = date
    else:
        start = date
        end = offset
        is_neg = True

    time_delta = relativedelta.relativedelta(end, start)
    month_interval = time_delta.months + (time_delta.years * 12)
    if is_neg:
        month_interval = -month_interval
    result = {
        "month_interval": month_interval
    }
    if reference["period"] == "day":
        day_interval = (end - start).days
        if is_neg:
            day_interval = -day_interval
        result["day_interval"] = day_interval
    return result


def date_interval(data_values):
    if not has_value(data_values):
        return None
    """Calculates a date interval from a given date relative to the reference date and format specified in the manifest.

    Args:
        data_values: a values dict with a date

    Returns:
        A dictionary with calculated month_interval and optionally a day_interval depending on the specified
        date_resolution.
    """
    try:
        reference = INDEXED_DATA["data"]["CALCULATED"][IDENTIFIER]["REFERENCE_DATE"][0]
    except KeyError:
        #_warn(message="No reference date found to calculate date_interval: check the reference_date is specified in the manifest or if it is missing for this donor",
        #      input_values=data_values)
        return None
    return _date_interval(data_values, reference, DATE_FORMAT)


def int_to_date_interval_json(data_values):
    """Converts an integer date interval into JSON format.

    Args:
        data_values: a values dict with an integer.

    Returns:
        A dictionary with a calculated month_interval and optionally a day_interval depending on the specified date_resolution in the donor file.
    """
    # Dates are by nature messy.  This function does not account for leap years and February's 28 days, but is close enough.
    if integer(data_values) is None:
        return
    # Either month or day date resolutions are permitted.
    try:
        resolution = INDEXED_DATA["data"]["Donor"][IDENTIFIER]["date_resolution"][0]
    except KeyError:
        raise MappingError("No date_resolution found to specify date interval resolution: is there a date_resolution specified in the donor file?", field_level=2)
    # Format as JSON.  Always include a month_interval.  day_interval is optional.
    if resolution == "month":
        return {resolution + "_interval": integer(data_values)}
    if resolution == "day":
        date_interval = {"day_interval": integer(data_values)}
        # Calculate month_interval from day_interval
        day_integer = integer(data_values)
        if day_integer < 0:
            sign = -1
        else:
            sign = 1
        if sign * day_integer <= 365:
            date_interval["month_interval"] = sign * math.floor(sign * day_integer / 30)
        else: # Calculate 12 months per year and remaining months.
            date_interval["month_interval"] = sign * (12 * math.floor(sign * day_integer / 365) + math.floor((sign * day_integer % 365) / 30))
    return date_interval


def set_neg_99_blank_int(data_values):
    """Sets to blank if -99 used to indicate a value is not available or returns input value"""
    val = single_val(data_values)
    try:
        if float(val) == -99:
            return None
        else:
            return int(val)
    except TypeError:
        return None


def set_neg_99_blank_float(data_values):
    """Sets to blank if -99 used to indicate a value is not available or returns input value"""
    val = single_val(data_values)
    if val:
        if float(val) == -99:
            return None
        else:
            return float(val)
    else:
        return None


def numeric_not_available(data_values):
    """Returns True if -99 used to indicate a value is not available"""
    val = single_val(data_values)
    if val:
        if float(val) == -99:
            return True
    else:
        return None


def has_value(data_values):
    """Returns a boolean based on whether the key in the mapping has a value."""
    if len(data_values.keys()) == 0:
        _warn(f"no values passed in")
    else:
        key = list(data_values.keys())[0]
        if not _is_null(data_values[key]):
            return True
    return False


def missing_reason(data_values):
    key = list(data_values.keys())[0]
    sheet = list(data_values[key].keys())[0]
    if not _is_null(data_values[key][sheet]):
        try:
            if int(data_values[key][sheet]) >= 0:
                return None
            elif int(data_values[key][sheet]) == -100:
                return ("Currently incomplete")
        except ValueError as e:
            pass
    return "Not available"


def single_val(data_values):
    """Parse a values dict and return the input as a single value.

    Args:
        data_values: a dict with values to be squashed

    Returns:
        A single value with any null values removed
        None if list is empty or contains only 'nan', 'NaN', 'NAN'

    Raises:
        MappingError if multiple values found
    """
    all_items = list_val(data_values)
    if len(all_items) == 0:
        return None
    all_items = set(all_items)
    if None in all_items:
        all_items.remove(None)
    if len(all_items) == 0:
        return None
    if len(all_items) > 1:
        raise MappingError(f"More than one value was found for {list(data_values.keys())[0]} in {data_values}", field_level=3)
    result = list(all_items)[0]
    if result is not None and result.lower() == 'nan':
        result = None
    return result

def list_val(data_values):
    """
    Takes a mapping with possibly multiple values from multiple sheets and returns an array of values.

    Args:
        data_values: a values dict with a list of values
    Returns:
        The list of values
    """
    all_items = []
    if has_value(data_values):
        col = list(data_values.keys())[0]
        for sheet in data_values[col].keys():
            if "list" in str(type(data_values[col][sheet])):
                all_items.extend(data_values[col][sheet])
            else:
                all_items.append(data_values[col][sheet])
    return all_items


def pipe_delim(data_values):
    """Takes a string and splits it into an array based on a pipe delimiter.

    Args:
         data_values: values dict with single pipe-delimited string, e.g. "a|b|c"

    Returns:
        a list of strings split by pipe, e.g. ["a","b","c"]
    """
    val = single_val(data_values)
    if val is not None:
        return val.split('|')
    return None


def placeholder(data_values):
    """Return a dict with a placeholder key."""
    return {"placeholder": data_values}


def index_val(data_values):
    """Take a mapping with possibly multiple values from multiple sheets and return an array."""
    all_items = []
    if has_value(data_values):
        col = list(data_values.keys())[0]
        for sheet in data_values[col].keys():
            if "list" in str(type(data_values[col][sheet])):
                all_items.extend(data_values[col][sheet])
            else:
                all_items.append(data_values[col][sheet])
    return all_items


def flat_list_val(data_values):
    """Take a list mapping and break up any stringified lists into multiple values in the list.

    Attempts to use ast.literal_eval() to parse the list, uses split(',') if this fails.

    Args:
        data_values: a values dict with a stringified list, e.g. "['a','b','c']"
    Returns:
        A parsed list of items in the list, e.g. ['a', 'b', 'c']
    """
    items = list_val(data_values)
    all_items = []
    for item in items:
        if item is not None:
            try:
                result = ast.literal_eval(item)
                if "list" in str(type(result)):
                    all_items.extend(result)
            except Exception:
                all_items.extend(map(lambda x: x.strip(), item.split(",")))
    return all_items


def concat_vals(data_values):
    """Concatenate several data values

    Args:
        data_values: a values dict with a list of values

    Returns:
        A concatenated string
    """
    result = []
    for x in data_values:
        result.extend(data_values[x].values())
    return "_".join(result)


def boolean(data_values):
    """Convert value to boolean.

    Args:
        data_values: A string to be converted to a boolean

    Returns:
        A boolean based on the input,
        `False` if value is in ["No", "no", "N", "n", "False", "false", "F", "f"]
        `True` if value is in ["Yes", "yes", "Y", "y", True", "true", "T", "t"]
        None if value is in [`None`, "nan", "NaN", "NAN"]
        None otherwise
    """
    cell = single_val(data_values)
    if cell is None or cell.lower().strip() == "nan":
        return None
    if cell.lower().strip()[0] == "n" or cell.lower().strip()[0] == "f":
        return False
    if cell.lower().strip()[0] == "y" or cell.lower().strip()[0] == "t":
        return True
    return None


def integer(data_values):
    """Convert a value to an integer.

    Args:
        data_values: a values dict with value to be converted to an int
    Returns:
        an integer version of the input value
    Raises:
        ValueError if int() cannot convert the input
    """
    cell = single_val(data_values)
    if cell is None or cell.lower() == "nan":
        return None
    try:
        return int(float(cell))
    except ValueError as e:
        _warn(e, data_values)
        return None


def floating(data_values):
    """Convert a value to a float.

    Args:
        data_values: A values dict

    Returns:
        A values dict with a string or integer converted to a float or None if null value

    Raises:
        ValueError by float() if it cannot convert to float.
    """
    cell = single_val(data_values)
    if cell is None or cell.lower() == "nan":
        return None
    try:
        return float(cell)
    except ValueError as e:
        _warn(e, data_values)
        return None


def ontology_placeholder(data_values):
    """Placeholder function to make a fake ontology entry.

    Should only be used for testing.

    Args:
        data_values: a values dict with a string value representing an ontology label

    Returns:
        a dict of the format:
        {"id": "placeholder","label": data_values}
    """
    if "str" in str(type(data_values)):
        return {
            "id": "placeholder",
            "label": data_values
        }
    return {
        "id": "placeholder",
        "label": single_val(data_values)
    }


def indexed_on(data_values):
    """Default indexing value for arrays.

    Args:
        data_values: a values dict of identifiers to be indexed

    Returns:
        a dict of the format:
        {"field": <identifier_field>,"sheet_name": <sheet_name>,"values": [<identifiers>]}
    """
    field = list(data_values.keys())[0]
    sheet = list(data_values[field].keys())[0]

    return {
        "field": field,
        "sheet": sheet,
        "values": data_values[field][sheet]
    }


def moh_indexed_on_donor_if_others_absent(data_values):
    """Maps an object to a donor if not otherwise linked.

    Specifically for the FollowUp object which can be linked to multiple objects.

    Args:
        **data_values: any number of values dicts with lists of identifiers, NOTE: values dict with donor identifiers
        must be specified first.

    Returns:
        a dict of the format:

            {'field': <field>, 'sheet': <sheet>, 'values': [<identifier or None>, <identifier or None>...]}

        Where the 'values' list contains a donor identifier if it should be linked to that donor or None if already
        linked to another object.
    """
    result = []
    field = list(data_values.keys())[0]
    sheet = list(data_values[field].keys())[0]

    for key in data_values:
        vals = list(data_values[key].values()).pop()
        for i in range(0, len(vals)):
            if len(result) <= i:
                result.append(None)
            if vals[i] is not None:
                if result[i] is None:
                    result[i] = vals[i]
                else:
                    result[i] = None
    return {
        "field": field,
        "sheet": sheet,
        "values": result
    }

def set_na_if_empty(data_values):
    """Returns the value, or 'Not available' if empty.

    Use sparingly.  This is only for rare fields that are required and have proven difficult or impossible to fill.

    Args:
        data_values: a values dict
    Returns:
        The value or 'Not available'
    """
    val = single_val(data_values)
    if val is None:
        return "Not available"
    else:
        return val

def _warn(message, input_values=None):
    """Warns a user when a mapping is unsuccessful with the IDENTIFIER and FIELD."""
    global IDENTIFIER
    if IDENTIFIER is not None and input_values is not None:
        print(f"WARNING for {IDENTIFIER_FIELD}={IDENTIFIER}: {message}. Input data: {input_values}")
    else:
        print(f"WARNING: {message}")
        if input_values is not None:
            print(f"WARNING: {message}. Input data: {input_values}")


def _info(message, input_values=None):
    """Provides information to a user  when there may be an issue, along with the IDENTIFIER and FIELD."""
    global IDENTIFIER
    if IDENTIFIER is not None and input_values is not None:
        print(f"INFO for {IDENTIFIER_FIELD}={IDENTIFIER}: {message}. Input data: {input_values}")
    else:
        print(f"INFO: {message}")
        if input_values is not None:
            print(f"INFO: {message}. Input data: {input_values}")


def _push_to_stack(sheet, id, rownum):
    INDEX_STACK.append(
        {
            "sheet": sheet,
            "id": id,
            "rownum": rownum
        }
    )
    if VERBOSE:
        print(f"Pushed to stack: {INDEX_STACK}")


def _pop_from_stack():
    if VERBOSE:
        print("Popped from stack")
    if len(INDEX_STACK) > 0:
        return INDEX_STACK.pop()
    else:
        return None


def _peek_at_top_of_stack():
    val = INDEX_STACK[-1]
    if VERBOSE:
        print(json.dumps(val, indent=2))
    return {
        "sheet": val["sheet"],
        "id": val["id"],
        "rownum": val["rownum"]
    }


def _is_null(cell):
    """Convert nan, None, '' to boolean."""
    if cell == 'nan' or cell is None or cell == '':
        return True
    return False


def _single_map(mapping, field):
    """Parse the contents for the specified field from the template."""
    return single_val({field: mapping[field]})
