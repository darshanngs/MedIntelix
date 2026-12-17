from modules.food_recommendations import build_food_recommendations
import fitz
import re


def value(name, result="1", status="LOW", reference_range="2-4", unit="unit"):
    return {
        "test_name": name, "result": result, "unit": unit,
        "reference_range": reference_range, "status": status,
    }


def cards(*values, **preferences):
    return build_food_recommendations(list(values), **preferences)["cards"]


def test_low_hemoglobin_without_iron_studies_gets_general_foods_not_iron_treatment():
    card = cards(value("Hemoglobin"))[0]
    assert card["status"] == "LOW"
    assert any(food["name"] == "Oats" for food in card["foods"])
    assert not any(food["name"] == "Lentils" for food in card["foods"])
    assert "do not establish a specific nutrient deficiency" in card["why"]


def test_low_mcv_and_mch_do_not_prescribe_iron():
    result = cards(value("MCV"), value("MCH"))
    assert len(result) == 2
    assert all(card["foods"] and "evaluation" in card["guidance"] for card in result)
    assert all("iron" not in ", ".join(card["nutrients"]).lower() for card in result)


def test_low_b12_and_vitamin_d_have_food_and_fortified_options():
    b12 = cards(value("Vitamin B12"))[0]
    vitamin_d = cards(value("Vitamin D"))[0]
    assert any("Fortified" in food["name"] for food in b12["foods"])
    assert any("Fortified" in food["name"] for food in vitamin_d["foods"])
    assert "Food alone" in vitamin_d["guidance"]


def test_calcium_and_folate_food_suggestions():
    calcium = cards(value("Calcium"))[0]
    folate = cards(value("Folate"))[0]
    assert any(food["name"] == "Ragi (finger millet)" for food in calcium["foods"])
    assert any(food["name"] == "Spinach" for food in folate["vegetables"])


def test_high_lipids_and_glucose_use_general_food_education():
    high = lambda name: value(name, "8", "HIGH", "2-4")
    ldl = cards(high("LDL"))[0]
    triglycerides = cards(high("Triglycerides"))[0]
    glucose = cards(high("HbA1c"))[0]
    assert any(food["name"] == "Oats" for food in ldl["foods"])
    assert "sugary drinks" in triglycerides["why"]
    assert "do not treat diabetes" in glucose["guidance"]


def test_multiple_abnormal_values_exclude_normal_results():
    result = cards(value("Hemoglobin"), value("Vitamin D", "30", "NORMAL", "20-50"))
    assert len(result) == 1
    assert result[0]["parameter"] == "Hemoglobin"


def test_range_classification_overrides_stated_status_and_missing_range_uses_status():
    assert cards(value("Hemoglobin", "5", "NORMAL", "10-15"))[0]["status"] == "LOW"
    assert cards(value("Hemoglobin", "12", "LOW", "10-15")) == []
    assert cards(value("Hemoglobin", "18", "NORMAL", "10-15"))[0]["status"] == "HIGH"
    assert cards(value("Hemoglobin", "5", "LOW", None))[0]["status"] == "LOW"


def test_unreadable_or_missing_results_do_not_generate_cards():
    assert cards(value("Hemoglobin", None)) == []
    assert cards(value("Hemoglobin", "unreadable")) == []


def test_vegan_and_allergy_preferences_filter_conflicting_foods():
    result = cards(value("Vitamin B12"), diet="vegan", allergies=["dairy", "eggs", "fish"])[0]
    assert result["foods"]
    assert all(food["name"] not in {"Milk", "Curd", "Eggs", "Fish"} for food in result["foods"])
    assert any(food["name"] == "Fortified nutritional yeast" for food in result["foods"])


def test_vegetarian_and_nonvegetarian_b12_recommendations_keep_valid_alternatives():
    vegetarian = cards(value("Vitamin B12"), diet="vegetarian")[0]
    nonvegetarian = cards(value("Vitamin B12"), diet="non-vegetarian")[0]
    vegetarian_names = {food["name"] for food in vegetarian["foods"]}
    nonvegetarian_names = {food["name"] for food in nonvegetarian["foods"]}
    assert {"Milk", "Eggs", "Fortified breakfast cereal"}.issubset(vegetarian_names)
    assert not {"Fish", "Lean meat"}.intersection(vegetarian_names)
    assert {"Fish", "Fortified plant-based milk"}.issubset(nonvegetarian_names)


def test_avoided_food_is_excluded_and_unsupported_parameter_is_explained():
    result = cards(value("Hemoglobin"), avoids=["Spinach"])[0]
    assert all(food["name"] != "Spinach" for food in result["foods"] + result["vegetables"])
    rbc = cards(value("RBC Count"))[0]
    assert rbc["foods"]
    assert "not established" in rbc["why"]


def test_supported_blood_parameters_all_receive_abnormal_cards():
    values = [
        value("RBC Count", "8", "HIGH"),
        value("WBC Count"),
        value("Platelet Count", "8", "HIGH"),
        value("PCV"),
        value("MCHC"),
        value("RDW", "8", "HIGH"),
        value("Serum Iron"),
        value("Ferritin"),
        value("Folate"),
    ]
    result = cards(*values)
    assert [card["parameter"] for card in result] == [item["test_name"] for item in values]
    assert all(card["result"] and card["reference_range"] for card in result)
    assert all(card["explanation"] and card["nutritional_relevance"] for card in result)
    assert all(cards(value(name))[0]["foods"] for name in ("WBC", "Platelet Count", "RBC Count", "PCV"))
    assert not cards(value("RDW"))[0]["foods"]
    assert "does not reduce or raise WBC as treatment" in cards(value("WBC"))[0]["why"]
    full_name = cards(value("Mean Corpuscular Hemoglobin Concentration"))[0]
    assert "concentration" in full_name["explanation"]


def test_low_hemoglobin_indices_and_ferritin_are_interpreted_together():
    result = build_food_recommendations([
        value("Haemoglobin", "8", "LOW", "12-16", "g/dL"),
        value("MCV", "70", "LOW", "80-100", "fL"),
        value("MCH", "20", "LOW", "27-33", "pg"),
        value("Ferritin", "5", "LOW", "15-150", "ng/mL"),
    ])
    assert result["combined_analysis"][0]["title"] == "Possible iron-deficiency pattern"
    assert "not a diagnosis" in result["combined_analysis"][0]["explanation"]
    mcv = next(card for card in result["cards"] if card["parameter"] == "MCV")
    assert any(food["name"] == "Lentils" for food in mcv["foods"])
    assert mcv["combined_analysis"]
    assert any(food["name"] == "Guava" for food in mcv["fruits"])
    assert any(food["name"] == "Spinach" for food in mcv["vegetables"])


def test_low_mcv_with_normal_iron_studies_does_not_suggest_iron_foods():
    result = build_food_recommendations([
        value("Hemoglobin", "8", "LOW", "12-16"),
        value("MCV", "70", "LOW", "80-100"),
        value("Serum Iron", "90", "NORMAL", "60-170"),
        value("Ferritin", "50", "NORMAL", "15-150"),
    ])
    assert "iron studies in range" in result["combined_analysis"][0]["title"]
    assert all(card["foods"] for card in result["cards"])
    assert all(
        "iron" not in ", ".join(card["nutrients"]).lower()
        and not any("iron" in food["nutrients"].lower() for food in card["foods"])
        for card in result["cards"]
    )
    assert "iron-rich foods" in result["combined_analysis"][0]["explanation"]


def test_preferences_never_silently_leave_a_food_card_empty():
    card = cards(
        value("Vitamin B12"),
        diet="vegan",
        avoids=[
            "Fortified breakfast cereal",
            "Fortified plant-based milk",
            "Fortified nutritional yeast",
        ],
    )[0]
    assert not card["foods"]
    assert "No listed foods match" in card["dietary_note"]


def test_saved_abnormal_cbc_sample_has_balanced_foods_without_claiming_count_correction(monkeypatch, tmp_path):
    import modules.report_generator as generator

    monkeypatch.setattr(generator, "GENERATED_REPORTS_DIR", tmp_path)
    sample_values = [
        value("Haemoglobin", "10.2", "LOW", "13.0-17.0", "g/dL"),
        value("Total Leucocyte Count (WBC)", "12800", "HIGH", "4000-11000", "cells/uL"),
        value("Platelet Count", "480000", "HIGH", "150000-450000", "cells/uL"),
        value("Red Blood Cell Count", "3.8", "LOW", "4.5-5.9", "million/uL"),
        value("Haematocrit (PCV)", "32", "LOW", "40-50", "%"),
        value("Mean Corpuscular Volume (MCV)", "72", "LOW", "80-100", "fL"),
        value("Mean Corpuscular Haemoglobin (MCH)", "23.0", "LOW", "27-33", "pg"),
        value("Mean Corpuscular Hb Concentration (MCHC)", "30.5", "LOW", "32-36", "g/dL"),
    ]
    result = build_food_recommendations(sample_values)
    by_name = {card["parameter"]: card for card in result["cards"]}
    for name in (
        "Haemoglobin",
        "Red Blood Cell Count",
        "Haematocrit (PCV)",
        "Mean Corpuscular Volume (MCV)",
        "Mean Corpuscular Haemoglobin (MCH)",
        "Mean Corpuscular Hb Concentration (MCHC)",
        "Total Leucocyte Count (WBC)",
        "Platelet Count",
    ):
        card = by_name[name]
        assert card["foods"] and card["fruits"] and card["vegetables"]
        assert card["nutrient_benefits"]
        assert "iron" not in ", ".join(card["nutrients"]).lower()
    assert "does not reduce or raise WBC as treatment" in by_name["Total Leucocyte Count (WBC)"]["why"]
    assert "Specific food-based correction is not established" in by_name["Platelet Count"]["why"]
    assert "Low red-cell measures need context" in result["combined_analysis"][0]["title"]
    pdf_path = generator.generate_report_pdf(
        "444medicalforsoftarewtest.pdf",
        "existing abnormal CBC sample",
        "sample analysis",
        sample_values,
        result,
    )
    with fitz.open(pdf_path) as document:
        pdf_text = re.sub(r"\s+", " ", "\n".join(page.get_text() for page in document))
    assert "Oats" in pdf_text and "Apples" in pdf_text and "Carrots" in pdf_text
    assert "Possible nutritional factors" in pdf_text
    assert "Important nutrients" in pdf_text and "Nutritional Benefits" in pdf_text


def test_low_ferritin_links_iron_foods_across_the_red_cell_pattern():
    values = [
        value("Haemoglobin", "10.2", "LOW", "13.0-17.0", "g/dL"),
        value("RBC Count", "3.8", "LOW", "4.5-5.9", "million/uL"),
        value("Haematocrit", "32", "LOW", "40-50", "%"),
        value("MCHC", "30.5", "LOW", "32-36", "g/dL"),
        value("MCH", "23", "LOW", "27-33", "pg"),
        value("Ferritin", "5", "LOW", "15-150", "ng/mL"),
        value("Iron", "20", "LOW", "60-170", "ug/dL"),
        value("Vitamin B12", "165", "LOW", "200-900", "pg/mL"),
        value("Folate", "2", "LOW", "4-20", "ng/mL"),
    ]
    result = build_food_recommendations(values)
    for name in ("RBC Count", "Haematocrit", "MCHC", "MCH"):
        card = next(card for card in result["cards"] if card["parameter"] == name)
        assert any(food["name"] == "Lentils" for food in card["foods"])
        assert card["combined_analysis"]
    b12 = next(card for card in result["cards"] if card["parameter"] == "Vitamin B12")
    folate = next(card for card in result["cards"] if card["parameter"] == "Folate")
    assert any(food["name"] == "Eggs" for food in b12["foods"])
    assert any(food["name"] == "Fortified plant-based milk" for food in b12["foods"])
    assert any(food["name"] == "Spinach" for food in folate["vegetables"])
    assert any("red blood cell formation" in text for text in folate["nutrient_benefits"])


def test_high_mcv_with_low_b12_and_folate_shows_the_measured_nutrient_sources():
    result = build_food_recommendations([
        value("MCV", "105", "HIGH", "80-100", "fL"),
        value("Vitamin B12", "165", "LOW", "200-900", "pg/mL"),
        value("Folate", "2", "LOW", "4-20", "ng/mL"),
    ])
    mcv = next(card for card in result["cards"] if card["parameter"] == "MCV")
    assert "High MCV with a low B12 or folate result" in result["combined_analysis"][0]["title"]
    assert any(food["name"] == "Fortified plant-based milk" for food in mcv["foods"])
    assert any(food["name"] == "Spinach" for food in mcv["vegetables"])
    assert "food alone may not correct a confirmed deficiency" in mcv["guidance"]


def test_pdf_includes_all_recommendation_cards(monkeypatch, tmp_path):
    import modules.report_generator as generator

    monkeypatch.setattr(generator, "GENERATED_REPORTS_DIR", tmp_path)
    values = [value("Hemoglobin"), value("Vitamin B12")]
    recommendations = build_food_recommendations(values)
    path = generator.generate_report_pdf("sample.pdf", "report", "analysis", values, recommendations)
    with fitz.open(path) as document:
        text = "\n".join(page.get_text() for page in document)
    text = re.sub(r"\s+", " ", text)
    assert "Personalized Food & Nutrition Recommendations" in text
    assert "Hemoglobin" in text and "Vitamin B12" in text
    assert "Lentils" in text and "Fortified" in text
    assert re.sub(r"\s+", " ", recommendations["disclaimer"]) in text


def test_pdf_includes_combined_pattern_and_food_benefit_content(monkeypatch, tmp_path):
    import modules.report_generator as generator

    monkeypatch.setattr(generator, "GENERATED_REPORTS_DIR", tmp_path)
    values = [
        value("Hemoglobin", "8", "LOW", "12-16", "g/dL"),
        value("MCV", "70", "LOW", "80-100", "fL"),
        value("Ferritin", "5", "LOW", "15-150", "ng/mL"),
    ]
    recommendations = build_food_recommendations(values)
    path = generator.generate_report_pdf("combined.pdf", "report", "analysis", values, recommendations)
    with fitz.open(path) as document:
        text = re.sub(r"\s+", " ", "\n".join(page.get_text() for page in document))
    assert "Possible iron-deficiency pattern" in text
    assert "Low hemoglobin" in text
    assert "Laboratory reference range: 12-16" in text
    assert "Possible nutritional factors" in text
    assert "Foods" in text and "Fruits" in text and "Vegetables" in text
    assert "Nutritional Benefits" in text
    assert "Iron, folate, protein, fibre" in text
