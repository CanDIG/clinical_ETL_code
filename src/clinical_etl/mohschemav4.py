import json
import dateparser
from schema import BaseSchema, ValidationError


"""
A class for the representation of a ProgramWithClinicalData (MoHCCN data model v4) object in Katsu.
"""

class MoHSchemaV4(BaseSchema):
    # The MoHCCN v4 clinical packet is rooted at the donor (DonorWithClinicalDataSchema).
    # Program metadata is a separate, standalone ingestable object (ProgramIngestSchema)
    # and is handled as a second root; see program_validation_schema and root_specs().
    schema_name = "DonorWithClinicalDataSchema"
    base_name = "DONOR"

    ## Following are specific checks for required fields in the MoH data model, as well as checks for conditionals specified in the model.
    validation_schema = {
        "donors": {
            "id": "submitter_donor_id",
            "name": "Donor",
            "required_fields": [
                "submitter_donor_id",
                "gender",
                "sex_at_birth",
                "is_deceased",
                "date_resolution"
            ],
            "nested_schemas": [
                "primary_diagnoses",
                "comorbidities",
                "exposures",
                "biomarkers",
                "followups"
            ]
        },
        "primary_diagnoses": {
            "id": "submitter_primary_diagnosis_id",
            "name": "Primary Diagnosis",
            "required_fields": [
                "submitter_primary_diagnosis_id",
                "cancer_type_code",
                "primary_site",
                "basis_of_diagnosis",
            ],
            "nested_schemas": [
                "specimens",
                "treatments",
                "followups"
            ]
        },
        "specimens": {
            "id": "submitter_specimen_id",
            "name": "Specimen",
            "required_fields": [
                "submitter_specimen_id",
                "specimen_type",
                "specimen_tissue_source",
                "tumour_normal_designation",
                "specimen_anatomic_location",
            ],
            "nested_schemas": [
                "sample_registrations"
            ]
        },
        "sample_registrations": {
            "id": "submitter_sample_id",
            "name": "Sample Registration",
            "required_fields": [
                "submitter_sample_id",
                "sample_type"
            ],
            "nested_schemas": []
        },
        "treatments": {
            "id": "submitter_treatment_id",
            "name": "Treatment",
            "required_fields": [
                "submitter_treatment_id",
                "treatment_type",
                "is_primary_treatment",
                "treatment_intent",
            ],
            "nested_schemas": [
                "systemic_therapies",
                "radiations",
                "surgeries",
                "radiopharmaceutical_therapies",
                "followups"
            ]
        },
        "systemic_therapies": {
            "id": None,
            "name": "Systemic Therapy",
            "required_fields": [
                "systemic_therapy_type",
                "drug_reference_database",
                "drug_reference_identifier",
                "drug_name",
            ],
            "nested_schemas": [],
        },
        "radiations": {
            "id": None,
            "name": "Radiation",
            "required_fields": [
                "radiation_therapy_modality",
                "radiation_therapy_type",
                "anatomical_site_irradiated",
                "radiation_therapy_dosage"
            ],
            "nested_schemas": []
        },
        "surgeries": {
            "id": None,
            "name": "Surgery",
            "required_fields": [
                "surgery_reference_database",
                "surgery_reference_identifier",
                "surgery_type",
                "surgery_site",
                "surgery_location",
                "margins_status"
            ],
            "nested_schemas": []
        },
        "radiopharmaceutical_therapies": {
            "id": None,
            "name": "Radiopharmaceutical Therapy",
            "required_fields": [
                "rxnorm_code",
                "agent_name",
                "drug_dose_units"
            ],
            "nested_schemas": []
        },
        "biomarkers": {
            "id": None,
            "name": "Biomarker",
            "required_fields": [],
            "nested_schemas": []
        },
        "followups": {
            "id": "submitter_follow_up_id",
            "name": "Follow Up",
            "required_fields": [
                "submitter_follow_up_id",
                "disease_status_at_followup"
            ],
            "nested_schemas": []
        },
        "comorbidities": {
            "id": None,
            "name": "Comorbidity",
            "required_fields": [
                "comorbidity_type_code"
            ],
            "nested_schemas": []
        },
        "exposures": {
            "id": None,
            "name": "Exposure",
            "required_fields": [],
            "nested_schemas": []
        }
    }

    ## Program metadata is a separate top-level ingestable object in v4 (ProgramIngestSchema).
    ## It is validated as its own root, not nested under donors.
    program_validation_schema = {
        "programs": {
            "id": "program_id",
            "name": "Program",
            "required_fields": [
                "program_id",
                "program_name",
                "program_description",
                "status",
                "context",
                "principal_investigators",
                "lead_organizations",
                "funding_sources",
            ],
            "nested_schemas": []
        }
    }

    def root_specs(self):
        # v4 emits two top-level arrays: donors (clinical tree) and programs (metadata).
        # Each tuple is (openapi component name, sheet-name prefix, validation schema).
        return [
            (self.schema_name, self.base_name, self.validation_schema),
            ("ProgramIngestSchema", "PROGRAM", self.program_validation_schema),
        ]

    def validate_programs(self, map_json):
        for prop in map_json:
            match prop:
                case "pancan_cohort":
                    if map_json["pancan_cohort"] == "Yes":
                        if "pancan_id" not in map_json:
                            self.warn("pancan_id required if pancan_cohort is Yes")

    def validate_donors(self, map_json):
        for prop in map_json:
            match prop:
                case "date_of_birth":
                    self._validate_missing_reason(map_json, "date_of_birth")
                case "date_of_death":
                    self._validate_missing_reason(map_json, "date_of_death")
                case "is_deceased":
                    if map_json["is_deceased"] == "Yes":
                        if "cause_of_death" not in map_json:
                            self.warn("cause_of_death required if is_deceased = Yes")
                        if "date_of_death" not in map_json:
                            self.warn("date_of_death required if is_deceased = Yes")
                        if "date_of_death_is_estimated" not in map_json:
                            self.warn("date_of_death_is_estimated required if is_deceased = Yes")
                case "lost_to_followup_reason":
                    if map_json["lost_to_followup_reason"] is not None:

                        if ("lost_to_followup" in map_json and map_json["lost_to_followup"] != "Yes") or "lost_to_followup" not in map_json:
                            self.warn(
                                "lost_to_followup_reason should only be submitted if lost_to_followup == Yes")
                case "lost_to_followup":
                    if map_json["lost_to_followup"] == "Yes":
                        if "lost_to_followup_reason" not in map_json:
                            self.warn("lost_to_followup_reason required if lost_to_followup == Yes")
                case "date_of_death_is_estimated":
                    if map_json["date_of_death_is_estimated"] is not None:
                        if map_json["is_deceased"] != "Yes" and map_json["date_of_death_is_estimated"] != "Not applicable":
                            self.fail("date_of_death_is_estimated should be Not applicable if is_deceased is not Yes")
                case "cause_of_death":
                    if map_json["cause_of_death"] is not None:
                        if map_json["is_deceased"] != "Yes" and map_json["cause_of_death"] != "Not applicable":
                            self.fail("cause_of_death should be Not applicable if is_deceased is not Yes")
                case "primary_diagnoses":
                    birth = None
                    death = None
                    if len(map_json["primary_diagnoses"]) > 0:
                        if "date_of_birth" in map_json and map_json["date_of_birth"] not in [None, '']:
                            if "dict" in str(type(map_json["date_of_birth"])):
                                birth = map_json["date_of_birth"]["month_interval"]
                            else:
                                birth = dateparser.parse(map_json["date_of_birth"]).date()
                        if "date_of_death" in map_json and map_json["date_of_death"] not in [None, '']:
                            if "dict" in str(type(map_json["date_of_death"])):
                                death = map_json["date_of_death"]["month_interval"]
                            else:
                                death = dateparser.parse(map_json["date_of_death"]).date()
                        diagnoses_dates = {}
                        for diagnosis in map_json["primary_diagnoses"]:
                            diagnosis_date = None
                            if "date_of_diagnosis" in diagnosis and diagnosis["date_of_diagnosis"] not in [None, '']:
                                if "dict" in str(type(diagnosis["date_of_diagnosis"])):
                                    diagnosis_date = diagnosis["date_of_diagnosis"]["month_interval"]
                                else:
                                    diagnosis_date = dateparser.parse(diagnosis["date_of_diagnosis"]).date()
                                diagnoses_dates[diagnosis['submitter_primary_diagnosis_id']] = diagnosis_date
                                if 'death' in locals() and death not in [None, ''] and diagnosis_date > death:
                                    self.fail(f"{diagnosis['submitter_primary_diagnosis_id']}: date_of_death cannot be earlier than date_of_diagnosis")
                                if 'birth' in locals() and birth not in [None, ''] and diagnosis_date < birth:
                                    self.fail(f"{diagnosis['submitter_primary_diagnosis_id']}: date_of_birth cannot be later than date_of_diagnosis")
                            if "treatments" in diagnosis and len(diagnosis["treatments"]) > 0:
                                for treatment in diagnosis["treatments"]:
                                    treatment_start = None
                                    treatment_end = None
                                    if "treatment_start_date" in treatment and treatment["treatment_start_date"] not in [None, '']:
                                        if "dict" in str(type(treatment["treatment_start_date"])):
                                            treatment_start = treatment["treatment_start_date"]['month_interval']
                                        else:
                                            treatment_start = dateparser.parse(treatment["treatment_start_date"]).date()
                                    if "treatment_end_date" in treatment and treatment["treatment_end_date"] not in [None, '']:
                                        if "dict" in str(type(treatment["treatment_end_date"])):
                                            treatment_end = treatment["treatment_end_date"]['month_interval']
                                        else:
                                            treatment_end = dateparser.parse(treatment["treatment_end_date"]).date()
                                    if ('death' in locals() and death not in [None, ''] and
                                            'treatment_end' in locals() and treatment_end not in [None, '']
                                            and treatment_end > death):
                                        self.fail(f"{diagnosis['submitter_primary_diagnosis_id']} > {treatment['submitter_treatment_id']}: date_of_death cannot be earlier than treatment_end_date ")
                                    if ('diagnosis_date' in locals() and diagnosis_date not in [None, ''] and
                                            treatment_end not in [None, ''] and 'treatment_end' in locals() and
                                            treatment_end < diagnosis_date):
                                        self.warn(f"{diagnosis['submitter_primary_diagnosis_id']} > {treatment['submitter_treatment_id']}: date_of_diagnosis should be earlier than treatment_end_date ")
                                    if 'treatment_start' in locals() and treatment_start not in [None, '']:
                                        if 'death' in locals() and death not in [None, ''] and treatment_start > death:
                                            self.fail(
                                                    f"{diagnosis['submitter_primary_diagnosis_id']} > {treatment['submitter_treatment_id']}: treatment_start_date cannot be after date_of_death ")
                                        if 'birth' in locals() and birth not in [None, ''] and treatment_start < birth and treatment_start is not None:
                                            self.fail(f"{diagnosis['submitter_primary_diagnosis_id']} > {treatment['submitter_treatment_id']}: treatment_start_date cannot be before date_of_birth")
                                        if 'diagnosis_date' in locals() and diagnosis_date not in [None, ''] and treatment_start < diagnosis_date:
                                            self.warn(f"{diagnosis['submitter_primary_diagnosis_id']} > {treatment['submitter_treatment_id']}: treatment_start_date should not be before date_of_diagnosis")
                        diagnosis_values_list = list(diagnoses_dates.values())
                        if (len(diagnosis_values_list) > 0 and "int" in str(type(diagnosis_values_list[0])) and
                                0 not in diagnosis_values_list):
                            self.warn(f"Earliest primary_diagnosis.date_of_diagnosis.month_interval should be 0, current "
                                      f"month_intervals: {diagnoses_dates}")
                case "date_of_death":
                    if map_json["date_of_death"] is not None:
                        if map_json["is_deceased"] in ["No", "Not available"]:
                            self.fail("date_of_death should only be submitted if is_deceased = Yes")
                    if map_json["date_of_birth"] is not None and map_json["date_of_death"] is not None:
                        if "dict" in str(type(map_json["date_of_birth"])):
                            death = map_json["date_of_death"]["month_interval"]
                            birth = map_json["date_of_birth"]["month_interval"]
                        else:
                            death = dateparser.parse(map_json["date_of_death"]).date()
                            birth = dateparser.parse(map_json["date_of_birth"]).date()
                        if birth > death:
                            self.fail("date_of_death cannot be earlier than date_of_birth")
                case "biomarkers":
                    for x in map_json["biomarkers"]:
                        if "test_date" not in x or x["test_date"] is None:
                            self.warn("test_date is required for biomarkers not associated with nested events")
        if "primary_diagnoses" not in map_json:
            self.warn("A primary_diagnosis is required for donors")

    def validate_primary_diagnoses(self, map_json):
        if "date_of_diagnosis" not in map_json or map_json["date_of_diagnosis"] is None:
            self.warn("NOTE: cannot calculate any date intervals for this patient without date_of_diagnosis")
        if "clinical_tumour_staging_system" not in map_json and "pathological_tumour_staging_system" not in map_json:
            self.warn("Either clinical_tumour_staging_system or pathological_staging_system is required")
        for prop in map_json:
            match prop:
                case "date_of_diagnosis":
                    self._validate_missing_reason(map_json, "date_of_diagnosis")
                case "clinical_tumour_staging_system":
                    self.validate_staging_system(map_json, "clinical")
                case "pathological_tumour_staging_system":
                    self.validate_staging_system(map_json, "pathological")

    def validate_staging_system(self, map_json, staging_type):
        if "AJCC" in map_json[f"{staging_type}_tumour_staging_system"]:
            required_fields = [
                "t_category",
                "n_category",
                "m_category"
            ]
            for f in required_fields:
                if f"{staging_type}_{f}" not in map_json or map_json[f"{staging_type}_{f}"] is None:
                    self.warn(f"{staging_type}_{f} is required if {staging_type}_tumour_staging_system is AJCC")
        else:
            if f"{staging_type}_stage_group" not in map_json or map_json[f"{staging_type}_stage_group"] is None:
                self.warn(f"{staging_type}_stage_group is required for {staging_type}_tumour_staging_system {map_json[f'{staging_type}_tumour_staging_system']}")

    def validate_specimens(self, map_json):
        for prop in map_json:
            if prop == "specimen_collection_date":
                self._validate_missing_reason(map_json, "specimen_collection_date")
            elif "tumour_normal_designation" in map_json and map_json[prop] == "Tumour":
                required_fields = [
                    "reference_pathology_confirmed_diagnosis",
                    "reference_pathology_confirmed_tumour_presence",
                    "tumour_grading_system",
                    "tumour_grade",
                    "percent_tumour_cells_range",
                    "percent_tumour_cells_measurement_method",
                    "tumour_histological_type"
                ]
                for f in required_fields:
                    if f not in map_json:
                        self.warn(f"Tumour specimens require a {f}")

    def validate_sample_registrations(self, map_json):
        return

    def validate_treatments(self, map_json):
        self._validate_missing_reason(map_json, "treatment_start_date")
        self._validate_missing_reason(map_json, "treatment_end_date")
        self._validate_date_interval(map_json, "treatment_start_date", "treatment_end_date")
        for prop in map_json:
            if prop == "status_of_treatment":
                if map_json[prop] != "Treatment ongoing":
                    if "treatment_end_date" not in map_json:
                        self.warn("Treatment end date is required if status_of_treatment != Treatment ongoing")
                    if "systemic_therapies" in map_json:
                        for therapy in map_json["systemic_therapies"]:
                            if "end_date" not in therapy or therapy["end_date"] == None:
                                if "end_date_missing_reason" not in therapy or therapy["end_date_missing_reason"] == None:
                                    self.warn("Systemic therapy end date should be submitted if status_of_treatment != Treatment ongoing")
                    if "radiopharmaceutical_therapies" in map_json:
                        for therapy in map_json["radiopharmaceutical_therapies"]:
                            if "end_date" not in therapy or therapy["end_date"] == None:
                                if "end_date_missing_reason" not in therapy or therapy["end_date_missing_reason"] == None:
                                    self.warn(
                                        "Radiopharmaceutical Therapy end date should be submitted if status_of_treatment != Treatment ongoing")
                else:
                    if "treatment_end_date" in map_json:
                        self.fail("Treatment end date should not be submitted if status_of_treatment == Treatment ongoing")
            elif prop == "treatment_type" and map_json["treatment_type"] is not None:
                for t_type in map_json["treatment_type"]:
                    match t_type:
                        case "Systemic therapy":
                            if "systemic_therapies" not in map_json or len(map_json["systemic_therapies"]) == 0:
                                self.warn("Treatment type Systemic therapy should have one or more systemic therapies submitted")
                        case "Radiation therapy":
                            if "radiations" not in map_json or len(map_json["radiations"]) == 0:
                                self.warn("Treatment type Radiation therapy should have one or more radiation submitted")
                        case "Surgery":
                            if "surgeries" not in map_json or len(map_json["surgeries"]) == 0:
                                self.warn("Treatment type Surgery should have one or more surgery submitted")
                        case "Radiopharmaceutical Therapy":
                            if "radiopharmaceutical_therapies" not in map_json or len(map_json["radiopharmaceutical_therapies"]) == 0:
                                self.warn("Treatment type Radiopharmaceutical Therapy should have one or more radiopharmaceutical_therapies submitted")
            elif prop == "treatment_start_date" and map_json["treatment_start_date"] is not None:
                if "treatment_end_date" in map_json and map_json["treatment_end_date"] is not None:
                    if "systemic_therapies" in map_json and len(map_json["systemic_therapies"]) > 0:
                        for therapy in map_json["systemic_therapies"]:
                            therapy["treatment_start_date"] = map_json["treatment_start_date"]
                            therapy["treatment_end_date"] = map_json["treatment_end_date"]
                            self._validate_date_interval(therapy, "treatment_start_date", "start_date", name="Systemic therapy")
                            self._validate_date_interval(therapy, "end_date", "treatment_end_date", name="Systemic therapy")
                            therapy.pop("treatment_start_date")
                            therapy.pop("treatment_end_date")

    def validate_systemic_therapies(self, map_json):
        self._validate_missing_reason(map_json, "start_date")
        self._validate_missing_reason(map_json, "end_date")
        self._validate_date_interval(map_json, "start_date", "end_date")

        self._validate_missing_reason(map_json, "days_per_cycle")
        self._validate_missing_reason(map_json, "number_of_cycles")
        self._validate_missing_reason(map_json, "prescribed_cumulative_drug_dose")
        self._validate_missing_reason(map_json, "actual_cumulative_drug_dose")

        if "drug_dose_units" not in map_json or map_json["drug_dose_units"] is None:
            for x in ["prescribed_cumulative_drug_dose", "actual_cumulative_drug_dose"]:
                if x in map_json and map_json[x] is not None:
                    self.warn(f"drug_dose_units required if {x} is submitted")

    def validate_radiations(self, map_json):
        self._validate_missing_reason(map_json, "radiation_therapy_fractions")
        self._validate_missing_reason(map_json, "radiation_therapy_dosage")

        for prop in map_json:
            if prop == "radiation_boost" and map_json["radiation_boost"] == "Yes":
                if "reference_radiation_treatment_id" not in map_json or map_json["reference_radiation_treatment_id"] is None:
                    self.warn("reference_radiation_treatment_id required if radiation_boost = Yes")

    def validate_surgeries(self, map_json):
        self._validate_missing_reason(map_json, "tumour_length")
        self._validate_missing_reason(map_json, "tumour_width")
        self._validate_missing_reason(map_json, "greatest_dimension_tumour")

    def validate_radiopharmaceutical_therapies(self, map_json):
        self._validate_missing_reason(map_json, "start_date")
        self._validate_missing_reason(map_json, "end_date")
        self._validate_date_interval(map_json, "start_date", "end_date")

        self._validate_missing_reason(map_json, "cumulative_drug_dose")
        self._validate_missing_reason(map_json, "mass_value")
        self._validate_missing_reason(map_json, "number_of_cycles")

        if "radionuclide" not in map_json and "radionuclide_other" not in map_json:
            self.fail("radionuclide_other required if radionuclide is not submitted")
        for prop in map_json:
            if prop == "radionuclide_other" and "radionuclide" in map_json:
                self.fail("radionuclide should not be submitted if radionuclide_other is submitted")
            if prop == "mass_value":
                if map_json["mass_value"] is not None:
                    if "mass_unit_ucum" not in map_json or map_json["mass_unit_ucum"] is None:
                        self.warn("mass_unit_ucum required if mass_value is submitted")
    def validate_followups(self, map_json):
        self._validate_missing_reason(map_json, "date_of_followup")
        self._validate_missing_reason(map_json, "date_of_relapse")

        for prop in map_json:
            if prop == "disease_status_at_followup":
                states = [
                    "Distant progression",
                    "Loco-regional progression",
                    "Progression not otherwise specified",
                    "Relapse or recurrence"
                ]
                if map_json["disease_status_at_followup"] in states:
                    required_fields = [
                        "relapse_type",
                        "date_of_relapse",
                        "method_of_progression_status"
                    ]
                    for field in required_fields:
                        if field not in map_json:
                            self.warn(f"{field} is required if disease_status_at_followup is {map_json['disease_status_at_followup']}")
                    if "anatomic_site_progression_or_recurrence" not in map_json:
                        if "relapse_type" in map_json and map_json["relapse_type"] != "Biochemical progression":
                            self.warn(f"anatomic_site_progression_or_recurrence is required if disease_status_at_followup is {map_json['disease_status_at_followup']}")

    def validate_biomarkers(self, map_json):
        self._validate_missing_reason(map_json, "test_date")
        self._validate_missing_reason(map_json, "psa_level")
        self._validate_missing_reason(map_json, "ca125")
        self._validate_missing_reason(map_json, "cea")
        self._validate_missing_reason(map_json, "ca19_9")
        self._validate_missing_reason(map_json, "er_percent_positive")
        self._validate_missing_reason(map_json, "pr_percent_positive")

        for prop in map_json:
            match prop:
                case "hpv_pcr_status":
                    if map_json["hpv_pcr_status"] == "Positive" and "hpv_strain" not in map_json:
                        self.warn("If hpv_pcr_status is positive, hpv_strain is required")

    def validate_comorbidities(self, map_json):
        for prop in map_json:
            if prop == "laterality_of_prior_malignancy":
                if "prior_malignancy" not in map_json or map_json["prior_malignancy"] != "Yes":
                    self.fail("laterality_of_prior_malignancy should not be submitted unless prior_malignancy = Yes")

    def validate_exposures(self, map_json):
        is_smoker = False
        if "tobacco_smoking_status" not in map_json or map_json["tobacco_smoking_status"] is None:
            self.warn("tobacco_smoking_status required for exposure")
        else:
            if map_json["tobacco_smoking_status"] in [
                "Current reformed smoker for <= 15 years",
                "Current reformed smoker for > 15 years",
                "Current reformed smoker, duration not specified",
                "Current smoker"
            ]:
                is_smoker = True

            for prop in map_json:
                if prop == "tobacco_type":
                    if not is_smoker:
                        self.fail(f"tobacco_type cannot be submitted for tobacco_smoking_status = {map_json['tobacco_smoking_status']}")
                elif prop == "pack_years_smoked":
                    if not is_smoker:
                        self.fail(f"pack_years_smoked cannot be submitted for tobacco_smoking_status = {map_json['tobacco_smoking_status']}")

    def _validate_missing_reason(self, map_json, key):
        if (key in map_json and map_json[key] is None) or key not in map_json:
            if f"{key}_missing_reason" not in map_json or map_json[f"{key}_missing_reason"] is None:
                self.warn(f"{key}_missing_reason required if {key} is None")


    def _validate_date_interval(self, map_json, start_prop, end_prop, name=None):
        if start_prop in map_json and map_json[start_prop] is not None:
            if end_prop in map_json and map_json[end_prop] is not None:
                if "dict" in str(type(map_json[start_prop])):
                    start = map_json[start_prop]["month_interval"]
                    end = map_json[end_prop]["month_interval"]
                else:
                    start = dateparser.parse(map_json[start_prop]).date()
                    end = dateparser.parse(map_json[end_prop]).date()
                if start > end:
                    message = f"{start_prop} {start} cannot be after {end_prop} {end}."
                    if name is not None:
                        message = f"{name} {message}"
                    self.fail(message)
                    return
