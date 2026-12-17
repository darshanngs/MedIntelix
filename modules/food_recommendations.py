"""Rule-based, conservative nutrition education for explicitly abnormal results."""

import re
import unicodedata

from modules.safety_validator import MEDICAL_DISCLAIMER


DISCLAIMER = (
    "These food recommendations are for general nutritional education and do not "
    "replace medical diagnosis, treatment or advice from a qualified healthcare professional."
)

# This catalog is intentionally explicit: an unmatched parameter gets no food advice.
# Each food's diet and allergen tags let the UI filter declared preferences safely.
FOODS = {
    "spinach": ("Spinach", "Iron, folate", "Provides plant-based iron and folate.", {"vegetarian", "vegan"}, set()),
    "ragi": ("Ragi (finger millet)", "Iron, minerals", "Provides iron and other minerals as part of a varied diet.", {"vegetarian", "vegan"}, set()),
    "lentils": ("Lentils", "Iron, folate, protein, fibre", "Provide plant-based iron, folate and protein.", {"vegetarian", "vegan"}, set()),
    "chickpeas": ("Chickpeas", "Iron, folate, protein, fibre", "Provide plant-based iron, folate and protein.", {"vegetarian", "vegan"}, set()),
    "beans": ("Beans", "Iron, folate, fibre", "Provide folate, fibre and plant-based iron.", {"vegetarian", "vegan"}, set()),
    "pumpkin_seeds": ("Pumpkin seeds", "Iron, protein, unsaturated fats", "Provide plant-based iron and protein.", {"vegetarian", "vegan"}, {"seeds"}),
    "tofu": ("Tofu", "Iron, protein", "Provides plant-based iron and protein; nutrient amounts vary by product.", {"vegetarian", "vegan"}, {"soy"}),
    "lean_meat": ("Lean meat", "Iron, vitamin B12, protein", "Can provide heme iron, vitamin B12 and protein as part of a balanced diet.", {"non-vegetarian"}, set()),
    "milk": ("Milk", "Vitamin B12, calcium; vitamin D if fortified", "Provides B12 and calcium; check the label for vitamin D fortification.", {"vegetarian"}, {"dairy"}),
    "curd": ("Curd", "Vitamin B12, calcium, protein", "Provides B12 and calcium.", {"vegetarian"}, {"dairy"}),
    "eggs": ("Eggs", "Vitamin B12; some vitamin D", "Provide B12 and some vitamin D.", {"vegetarian", "non-vegetarian"}, {"eggs"}),
    "fish": ("Fish", "Vitamin B12, vitamin D; omega-3 in some fish", "Provides B12; oily fish can also provide vitamin D.", {"non-vegetarian"}, {"fish"}),
    "fortified_cereal": ("Fortified breakfast cereal", "Vitamin B12 (check label)", "Some products are fortified with B12; check the nutrition label.", {"vegetarian", "vegan"}, set()),
    "fortified_plant_milk": ("Fortified plant-based milk", "Vitamin B12 and/or calcium (check label)", "Fortification varies by product; check the nutrition label.", {"vegetarian", "vegan"}, set()),
    "fortified_nutritional_yeast": ("Fortified nutritional yeast", "Vitamin B12 (check label)", "Some products are fortified with B12; check the nutrition label.", {"vegetarian", "vegan"}, set()),
    "fortified_foods": ("Foods Fortified with Vitamin D", "Vitamin D (check label)", "Fortification varies by product; check the nutrition label.", {"vegetarian", "vegan"}, set()),
    "sesame": ("Sesame seeds", "Calcium", "Provide calcium; use in portions that suit your overall diet.", {"vegetarian", "vegan"}, {"seeds"}),
    "broccoli": ("Broccoli", "Folate, fibre", "Provides folate and fibre.", {"vegetarian", "vegan"}, set()),
    "leafy_greens": ("Other leafy greens", "Folate, fibre", "Provide folate and fibre.", {"vegetarian", "vegan"}, set()),
    "oats": ("Oats", "Soluble fibre (beta-glucan)", "Soluble fibre can support a heart-healthy eating pattern.", {"vegetarian", "vegan"}, {"gluten"}),
    "nuts": ("Unsalted nuts", "Fibre, unsaturated fats", "Provide fibre and unsaturated fats; consider allergies and portion size.", {"vegetarian", "vegan"}, {"nuts"}),
    "whole_grains": ("Whole grains", "Fibre", "Fibre-rich choices can support balanced meals and steadier glucose response.", {"vegetarian", "vegan"}, {"gluten"}),
    "nonstarchy_vegetables": ("Non-starchy vegetables", "Fibre", "Add fibre and variety to balanced meals.", {"vegetarian", "vegan"}, set()),
    "pulses": ("Pulses", "Fibre, plant protein", "Provide fibre and plant protein for balanced meals.", {"vegetarian", "vegan"}, set()),
    "fruit": ("Whole fruit", "Fibre", "Whole fruit provides fibre; prefer it to juice and keep portions appropriate to your care plan.", {"vegetarian", "vegan"}, set()),
    "apples": ("Apples", "Fibre", "A whole-fruit option for a varied, balanced diet.", {"vegetarian", "vegan"}, set()),
    "bananas": ("Bananas", "Fibre, potassium", "A whole-fruit option for a varied, balanced diet.", {"vegetarian", "vegan"}, set()),
    "berries": ("Berries", "Fibre, varied micronutrients", "A whole-fruit option for a varied, balanced diet.", {"vegetarian", "vegan"}, set()),
    "carrots": ("Carrots", "Fibre, varied micronutrients", "A vegetable option for a varied, balanced diet.", {"vegetarian", "vegan"}, set()),
    "bell_peppers": ("Bell peppers", "Vitamin C, fibre", "A vegetable option for a varied, balanced diet.", {"vegetarian", "vegan"}, set()),
    "amla": ("Amla", "Vitamin C", "Vitamin C helps the body absorb iron from plant foods.", {"vegetarian", "vegan"}, set()),
    "guava": ("Guava", "Vitamin C, fibre", "Vitamin C helps the body absorb iron from plant foods.", {"vegetarian", "vegan"}, set()),
    "oranges": ("Orange", "Vitamin C", "Vitamin C helps the body absorb iron from plant foods.", {"vegetarian", "vegan"}, set()),
    "lemon": ("Lemon", "Vitamin C", "Use with meals for vitamin C, which helps absorb plant-based iron.", {"vegetarian", "vegan"}, set()),
}

PARAMETERS = [
    {"key": "hemoglobin", "aliases": ["hemoglobin", "haemoglobin", "hb"], "explanation": "Hemoglobin is the protein in red blood cells that carries oxygen through the body.", "foods": ["spinach", "ragi", "lentils", "chickpeas", "beans", "pumpkin_seeds", "tofu", "lean_meat"], "fruits": ["amla", "guava", "oranges", "lemon"], "vegetables": ["spinach", "leafy_greens"], "nutrients": ["Iron (when deficiency is supported)", "Folate", "Vitamin B12 (when low/confirmed or otherwise indicated)", "Vitamin C with plant-based iron"], "why": "Iron, folate and vitamin B12 support red blood cell production when intake or deficiency is relevant. Vitamin C helps absorb plant-based iron. Low hemoglobin has many possible causes and does not by itself establish iron deficiency.", "guidance": "Discuss the result and possible cause with a healthcare professional. Do not start iron supplements based on hemoglobin alone."},
    {"key": "ferritin", "aliases": ["ferritin", "serum ferritin"], "explanation": "Ferritin is a blood protein commonly used to assess the body's iron stores; interpretation depends on clinical context.", "foods": ["spinach", "ragi", "lentils", "chickpeas", "beans", "pumpkin_seeds", "tofu", "lean_meat"], "fruits": ["amla", "guava", "oranges", "lemon"], "vegetables": ["spinach", "leafy_greens"], "nutrients": ["Iron", "Vitamin C with plant-based iron"], "why": "Iron-containing foods can contribute dietary iron, and vitamin C helps absorb plant-based iron. A low ferritin result needs interpretation with the rest of the report and clinical context.", "guidance": "Discuss low ferritin and its cause with a healthcare professional. Do not self-start iron supplements."},
    {"key": "iron", "aliases": ["iron", "serum iron"], "explanation": "A serum iron test measures iron circulating in the blood; it is interpreted with other iron studies and clinical context.", "foods": ["spinach", "ragi", "lentils", "chickpeas", "beans", "pumpkin_seeds", "tofu", "lean_meat"], "fruits": ["amla", "guava", "oranges", "lemon"], "vegetables": ["spinach", "leafy_greens"], "nutrients": ["Iron", "Vitamin C with plant-based iron"], "why": "Iron-containing foods can contribute dietary iron, and vitamin C helps absorb plant-based iron. A serum iron result alone does not establish iron deficiency.", "guidance": "Discuss the full iron profile with a healthcare professional before making targeted changes or taking supplements."},
    {"key": "mcv", "aliases": ["mcv", "mean corpuscular volume"], "explanation": "MCV measures the average size of red blood cells.", "foods": [], "fruits": [], "vegetables": [], "nutrients": [], "why": "Low MCV can occur with iron deficiency, thalassemia and other causes. The result alone cannot identify the cause, so cause-specific food advice is not appropriate.", "guidance": "Discuss evaluation with a healthcare professional before changing iron intake or taking supplements."},
    {"key": "mch", "aliases": ["mch", "mean corpuscular hemoglobin", "mean corpuscular haemoglobin"], "explanation": "MCH estimates the average amount of hemoglobin in each red blood cell.", "foods": [], "fruits": [], "vegetables": [], "nutrients": [], "why": "A low MCH can have several causes. Cause-dependent dietary advice requires other results or a confirmed deficiency.", "guidance": "Discuss the result and further evaluation alongside the full blood count with a healthcare professional."},
    {"key": "mchc", "aliases": ["mchc", "mean corpuscular hemoglobin concentration", "mean corpuscular haemoglobin concentration"], "explanation": "MCHC estimates the average concentration of hemoglobin within red blood cells.", "foods": [], "fruits": [], "vegetables": [], "nutrients": [], "why": "An abnormal MCHC is not a diagnosis. It may be interpreted with hemoglobin, MCV, iron studies and other clinical information; food changes are not established from this value alone.", "guidance": "Discuss this result with a healthcare professional rather than using food or supplements to correct the index."},
    {"key": "rbc", "aliases": ["rbc", "rbc count", "red blood cell count", "red cell count", "erythrocyte count"], "explanation": "The RBC count measures the number of red blood cells in a given volume of blood.", "foods": [], "fruits": [], "vegetables": [], "nutrients": [], "why": "RBC counts can be affected by hydration, oxygen levels, blood loss and many health conditions. Specific dietary correction is not established from the count alone; a varied diet supports general health.", "guidance": "A clinician should interpret this result with hemoglobin, hematocrit, red-cell indices and your health history. Food cannot be relied on to correct an abnormal count."},
    {"key": "wbc", "aliases": ["wbc", "wbc count", "white blood cell", "white blood cells", "white blood cell count", "white cell count", "leukocyte count"], "explanation": "The WBC count measures white blood cells, which are part of the immune system.", "foods": [], "fruits": [], "vegetables": [], "nutrients": [], "why": "WBC results can change with infection, inflammation, medicines and other conditions. A specific dietary correction is not established; a varied diet supports general health but does not reduce or raise WBC as treatment.", "guidance": "Medical evaluation is important to identify the cause, especially for markedly abnormal results or concerning symptoms. Do not use food to treat an abnormal WBC count."},
    {"key": "platelets", "aliases": ["platelet", "platelets", "platelet count", "thrombocyte count", "plt"], "explanation": "Platelets are blood components that help form clots and stop bleeding.", "foods": [], "fruits": [], "vegetables": [], "nutrients": [], "why": "Platelet counts may be affected by many medical conditions, medicines and other factors. Specific food-based correction is not established; a varied diet supports general health but food cannot be relied on to control platelet counts.", "guidance": "Discuss an abnormal platelet count with a healthcare professional. Seek timely care for unusual bleeding, bruising or clot-related symptoms."},
    {"key": "hematocrit", "aliases": ["hematocrit", "haematocrit", "hct", "pcv", "packed cell volume"], "explanation": "Hematocrit (PCV) is the proportion of blood volume made up by red blood cells.", "foods": [], "fruits": [], "vegetables": [], "nutrients": [], "why": "Hematocrit can vary with hydration and red-cell conditions among other causes. It does not by itself establish a nutrient deficiency or a dietary treatment.", "guidance": "Review this result with hemoglobin, RBC count and clinical context. Do not try to correct an abnormal hematocrit by changing diet or fluid intake without medical advice."},
    {"key": "rdw", "aliases": ["rdw", "rdw-cv", "rdw-sd", "red cell distribution width", "red blood cell distribution width"], "explanation": "RDW describes how much red blood cells vary in size.", "foods": [], "fruits": [], "vegetables": [], "nutrients": [], "why": "A high RDW is nonspecific and may occur with different blood or nutritional conditions. It cannot identify a deficiency on its own, so targeted foods are not recommended from RDW alone.", "guidance": "Discuss RDW with the rest of the blood count and any iron, B12 or folate results with a healthcare professional."},
    {"key": "b12", "aliases": ["vitamin b12", "b12", "cobalamin"], "explanation": "Vitamin B12 supports nerve function and red blood cell formation.", "foods": ["milk", "curd", "eggs", "fish", "lean_meat", "fortified_cereal", "fortified_plant_milk", "fortified_nutritional_yeast"], "fruits": [], "vegetables": [], "nutrients": ["Vitamin B12"], "why": "Animal foods and appropriately fortified products can provide B12. Vegetarian choices include dairy, eggs and fortified foods; vegan choices should be reliably fortified and checked on the label.", "guidance": "Food alone may not be sufficient for a confirmed deficiency; discuss the result and treatment options with a healthcare professional."},
    {"key": "vitamin_d", "aliases": ["vitamin d", "25-oh vitamin d", "25 hydroxyvitamin d", "25-hydroxyvitamin d", "25 oh d"], "explanation": "Vitamin D helps the body absorb calcium and supports bone and muscle function.", "foods": ["fish", "eggs", "milk", "fortified_foods"], "fruits": [], "vegetables": [], "nutrients": ["Vitamin D"], "why": "Oily fish, egg yolk and products fortified with vitamin D can contribute dietary vitamin D.", "guidance": "Food alone may not correct significant vitamin D deficiency. Discuss the result with a healthcare professional; do not start supplements from this report alone."},
    {"key": "calcium", "aliases": ["calcium", "serum calcium"], "explanation": "Calcium is important for bones, muscles and nerve signaling.", "foods": ["milk", "curd", "ragi", "sesame", "fortified_plant_milk"], "fruits": [], "vegetables": ["leafy_greens"], "nutrients": ["Calcium"], "why": "Dairy, ragi, sesame and appropriately fortified foods can contribute calcium; amounts and absorption vary.", "guidance": "An abnormal blood calcium result needs clinical interpretation; dietary intake is not a substitute for evaluating its cause."},
    {"key": "folate", "aliases": ["folate", "folic acid"], "explanation": "Folate supports cell division and red blood cell formation.", "foods": ["lentils", "beans", "chickpeas"], "fruits": [], "vegetables": ["spinach", "broccoli", "leafy_greens"], "nutrients": ["Folate"], "why": "Legumes and leafy vegetables are sources of folate.", "guidance": "Discuss a confirmed low result with a healthcare professional, especially before taking folic acid supplements."},
    {"key": "glucose", "aliases": ["glucose", "fasting blood sugar", "fasting glucose", "blood glucose", "blood sugar", "fbs", "ppbs", "random blood sugar"], "explanation": "Blood glucose is the amount of sugar in the blood at the time measured; interpretation depends on the test and context.", "foods": ["whole_grains", "pulses"], "fruits": ["fruit"], "vegetables": ["nonstarchy_vegetables"], "nutrients": ["Fibre as part of balanced meals"], "why": "Fibre-rich whole grains, pulses, vegetables and whole fruit can be part of balanced eating. Limit sugary drinks and excessive refined carbohydrates.", "guidance": "These suggestions do not treat diabetes or replace an individual care plan. Review high results with a healthcare professional."},
    {"key": "hba1c", "aliases": ["hba1c", "haemoglobin a1c", "hemoglobin a1c", "glycated hemoglobin", "glycated haemoglobin"], "explanation": "HbA1c reflects average blood glucose over roughly the previous few months.", "foods": ["whole_grains", "pulses"], "fruits": ["fruit"], "vegetables": ["nonstarchy_vegetables"], "nutrients": ["Fibre as part of balanced meals"], "why": "Fibre-rich whole grains, pulses, vegetables and whole fruit can be part of balanced eating. Limit sugary drinks and excessive refined carbohydrates.", "guidance": "These suggestions do not treat diabetes or replace prescribed treatment or an individual care plan. Review the result with a healthcare professional."},
    {"key": "ldl", "aliases": ["ldl", "ldl cholesterol", "low density lipoprotein"], "explanation": "LDL is a cholesterol-carrying particle; the result is interpreted with overall cardiovascular risk.", "foods": ["oats", "beans", "lentils", "nuts"], "fruits": ["fruit"], "vegetables": ["nonstarchy_vegetables"], "nutrients": ["Soluble fibre", "Fibre", "Unsaturated fats"], "why": "Oats and legumes provide soluble fibre; nuts provide fibre and unsaturated fats. These can fit a heart-healthy eating pattern.", "guidance": "Diet is one part of cardiovascular risk management and does not guarantee a particular cholesterol change."},
    {"key": "cholesterol", "aliases": ["total cholesterol", "cholesterol"], "explanation": "Total cholesterol summarizes cholesterol carried in different blood particles and is interpreted with the full lipid profile.", "foods": ["oats", "beans", "lentils", "nuts"], "fruits": ["fruit"], "vegetables": ["nonstarchy_vegetables"], "nutrients": ["Soluble fibre", "Fibre", "Unsaturated fats"], "why": "Oats and legumes provide soluble fibre; nuts provide fibre and unsaturated fats. These can fit a heart-healthy eating pattern.", "guidance": "Review the full lipid profile and overall risk with a healthcare professional."},
    {"key": "triglycerides", "aliases": ["triglycerides", "triglyceride", "tg"], "explanation": "Triglycerides are a type of fat measured in the blood.", "foods": ["whole_grains", "pulses", "nuts"], "fruits": ["fruit"], "vegetables": ["nonstarchy_vegetables"], "nutrients": ["Fibre", "Unsaturated fats as part of a balanced diet"], "why": "Balanced meals with fibre-rich foods may support general heart health. Reducing sugary drinks and excessive refined carbohydrates is appropriate general education.", "guidance": "These suggestions do not guarantee lower triglycerides. Review high results with a healthcare professional."},
]


def _normalise(text):
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _parameter_for(name):
    normalized = _normalise(name)
    hba1c = next(parameter for parameter in PARAMETERS if parameter["key"] == "hba1c")
    if any(
        normalized == _normalise(alias) or normalized.startswith(_normalise(alias) + " ")
        for alias in hba1c["aliases"]
    ) or normalized in {"hb a1c", "haemoglobin a1c", "hemoglobin a1c"}:
        return hba1c
    for parameter in sorted(
        PARAMETERS,
        key=lambda item: max(len(_normalise(alias)) for alias in item["aliases"]),
        reverse=True,
    ):
        aliases = {_normalise(alias) for alias in parameter["aliases"]}
        if normalized in aliases or any(
            (normalized.startswith(alias + " ") and set(normalized[len(alias):].split()).issubset({
                "serum", "plasma", "fasting", "random", "total", "count", "result",
                "level", "concentration", "25", "oh", "hydroxy", "active",
                "mcv", "mch", "mchc", "rbc", "wbc", "pcv", "hct",
            })) or normalized.endswith(" " + alias)
            for alias in aliases if len(alias) > 2
        ):
            return parameter
    return None


def _range_bounds(reference_range):
    if not reference_range:
        return None
    # Match an actual interval, rather than treating the range separator as a
    # minus sign on its upper bound. One-sided limits are not enough to classify.
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
    match = re.search(rf"({number})\s*(?:to|–|—|-)\s*({number})", str(reference_range).replace(",", ""), re.I)
    if not match:
        return None
    try:
        return float(match.group(1)), float(match.group(2))
    except ValueError:
        return None


def _status(value):
    result = value.get("result")
    reference = value.get("reference_range")
    result_text = str(result or "").replace(",", "").strip()
    number_pattern = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)"
    numeric_result = re.fullmatch(number_pattern, result_text)
    if not numeric_result and not re.fullmatch(r"[<>]=?\s*" + number_pattern, result_text):
        return None
    number = float(numeric_result.group(0)) if numeric_result else None
    bounds = _range_bounds(reference)
    if number is not None and bounds:
        low, high = bounds
        return "LOW" if number < low else "HIGH" if number > high else "NORMAL"
    stated = _normalise(value.get("status"))
    if stated in {"low", "below range", "below reference range", "below supplied reference range"}:
        return "LOW"
    if stated in {"high", "above range", "above reference range", "above supplied reference range"}:
        return "HIGH"
    if stated in {"normal", "within range", "within reference range", "within supplied reference range"}:
        return "NORMAL"
    return None


def _reported_statuses(medical_values):
    statuses = {}
    for value in medical_values or []:
        parameter = _parameter_for(value.get("test_name"))
        status = _status(value)
        if parameter and status:
            statuses.setdefault(parameter["key"], set()).add(status)
    return statuses


def _combined_patterns(statuses):
    patterns = []
    low_indices = {"mcv", "mch", "mchc"}.intersection(
        key for key, values in statuses.items() if "LOW" in values
    )
    red_cell_keys = {"hemoglobin", "rbc", "hematocrit", "mcv", "mch", "mchc"}
    low_red_cells = {
        key for key in red_cell_keys if "LOW" in statuses.get(key, set())
    }
    iron_keys = {"ferritin", "iron"}.intersection(statuses)
    low_ferritin = "LOW" in statuses.get("ferritin", set())
    iron_studies_normal = iron_keys == {"ferritin", "iron"} and all(
        statuses[key] == {"NORMAL"} for key in iron_keys
    )
    b12_folate_keys = {"b12", "folate"}
    low_b12_folate = {
        key for key in b12_folate_keys if "LOW" in statuses.get(key, set())
    }
    context_keys = (
        low_red_cells
        | iron_keys
        | low_b12_folate
    )

    if low_ferritin and low_red_cells:
        parameters = sorted(low_red_cells | {"ferritin"})
        if "iron" in statuses:
            parameters.append("iron")
        patterns.append({
            "title": "Possible iron-deficiency pattern",
            "explanation": (
                "Low ferritin together with low hemoglobin, RBC count, hematocrit or red-cell "
                "indices can fit an iron-related pattern. This is not a diagnosis; a clinician "
                "should interpret all blood-count and iron results in context."
            ),
            "parameters": parameters,
        })
    elif low_indices:
        title = (
            "Low red-cell indices with reported iron studies in range"
            if iron_studies_normal
            else "Low red-cell measures need context"
        )
        explanation = (
            "Low MCV, MCH or MCHC with the reported iron studies in range does not establish "
            "iron deficiency. Other causes are possible; do not treat these indices with "
            "iron-rich foods without clinical advice."
            if iron_studies_normal
            else "Low MCV, MCH or MCHC can have nutritional and non-nutritional causes. "
                 "The available results do not establish iron deficiency; review the full "
                 "blood count and iron studies with a healthcare professional before making "
                 "targeted dietary changes."
        )
        patterns.append({
            "title": title,
            "explanation": explanation,
            "parameters": sorted(context_keys | low_indices),
        })
    elif low_red_cells:
        patterns.append({
            "title": "Low red-cell measures need context",
            "explanation": (
                "Low hemoglobin, RBC count or hematocrit can have many causes. Without a "
                "confirmed nutritional deficiency, general food choices are not a treatment; "
                "interpret the full blood count and any iron, B12 or folate results with a clinician."
            ),
            "parameters": sorted(context_keys),
        })

    if "HIGH" in statuses.get("mcv", set()) and low_b12_folate:
        patterns.append({
            "title": "High MCV with a low B12 or folate result",
            "explanation": (
                "A high MCV together with a low vitamin B12 or folate result may fit a "
                "nutritional pattern, but other causes are possible. A healthcare professional "
                "should confirm the cause and discuss appropriate care."
            ),
            "parameters": sorted({"mcv"} | low_b12_folate | low_red_cells),
        })
    elif low_ferritin and not low_red_cells:
        patterns.append({
            "title": "Low ferritin result",
            "explanation": (
                "Low ferritin can indicate reduced iron stores, but it needs interpretation "
                "with the complete report and clinical context."
            ),
            "parameters": ["ferritin"],
        })
    return patterns


def _with_nutrient_sources(parameter, source_keys):
    parameter = dict(parameter)
    source_by_key = {item["key"]: item for item in PARAMETERS}
    for group in ("foods", "fruits", "vegetables", "nutrients"):
        combined = list(parameter[group])
        existing = {
            _normalise(item.split("(", 1)[0]) if group == "nutrients" else item
            for item in combined
        }
        for key in source_keys:
            for item in source_by_key[key][group]:
                identity = _normalise(item.split("(", 1)[0]) if group == "nutrients" else item
                if identity not in existing:
                    combined.append(item)
                    existing.add(identity)
        parameter[group] = combined
    return parameter


_GENERAL_BALANCED_FOODS = ["oats", "whole_grains", "pulses", "eggs"]
_GENERAL_BALANCED_FRUITS = ["apples", "bananas", "berries"]
_GENERAL_BALANCED_VEGETABLES = ["carrots", "broccoli", "bell_peppers"]

_NUTRIENT_BENEFITS = {
    "iron": "Supports hemoglobin production; targeted iron foods are relevant only when iron deficiency is supported.",
    "folate": "Supports cell division and red blood cell formation.",
    "vitamin b12": "Supports red blood cell formation and normal nerve function.",
    "vitamin c with plant based iron": "Helps the body absorb iron from plant foods when eaten with them.",
    "vitamin c": "Supports normal body functions and helps absorb plant-based iron when eaten with iron-containing foods.",
    "vitamin d": "Helps the body absorb calcium and supports bone and muscle function.",
    "calcium": "Supports bones, muscles and nerve signaling.",
    "protein": "Provides building blocks for growth and tissue maintenance; it is not a treatment for abnormal blood counts.",
    "fibre": "Supports digestion and can be part of a balanced eating pattern.",
    "soluble fibre": "Can support a heart-healthy eating pattern.",
    "a range of vitamins and minerals": "A varied diet supplies micronutrients needed for normal body functions; it does not correct an unexplained blood-count result.",
    "vitamin b12 and/or calcium": "Can contribute these nutrients when the product is appropriately fortified; check the label.",
    "fibre as part of balanced meals": "Supports balanced meals and digestion.",
    "unsaturated fats": "Can be part of a balanced eating pattern.",
}


def _general_balanced_options(parameter):
    parameter = dict(parameter)
    parameter["foods"] = list(_GENERAL_BALANCED_FOODS)
    parameter["fruits"] = list(_GENERAL_BALANCED_FRUITS)
    parameter["vegetables"] = list(_GENERAL_BALANCED_VEGETABLES)
    parameter["nutrients"] = ["Protein", "Fibre", "A range of vitamins and minerals"]
    return parameter


def _nutrient_benefits(nutrients):
    benefits = []
    for nutrient in nutrients:
        key = _normalise(str(nutrient).split("(", 1)[0])
        benefit = _NUTRIENT_BENEFITS.get(key)
        if benefit:
            benefits.append(f"{nutrient}: {benefit}")
    return benefits


def _food_items(keys, diet, allergens, avoids):
    selected = []
    for key in keys:
        name, nutrients, why, diets, food_allergens = FOODS[key]
        normalized_name = _normalise(name)
        if normalized_name in avoids or key in avoids:
            continue
        if diet == "vegan" and "vegan" not in diets:
            continue
        if diet == "vegetarian" and "vegetarian" not in diets:
            continue
        if allergens.intersection(food_allergens) or any(
            len(allergen) >= 3 and (allergen in normalized_name or normalized_name in allergen)
            for allergen in allergens
        ):
            continue
        selected.append({"name": name, "nutrients": nutrients, "why": why})
    return selected


def build_food_recommendations(medical_values, diet="general", allergies=None, avoids=None):
    """Return education cards for all extracted abnormal results."""
    values = medical_values or []
    statuses = _reported_statuses(values)
    patterns = _combined_patterns(statuses)
    allergy_set = {_normalise(item) for item in (allergies or []) if item}
    avoid_set = {_normalise(item) for item in (avoids or []) if item}
    for label, tag in (("milk", "dairy"), ("dairy", "dairy"), ("lactose", "dairy"), ("egg", "eggs"), ("eggs", "eggs"), ("fish", "fish"), ("peanut", "nuts"), ("walnut", "nuts"), ("cashew", "nuts"), ("almond", "nuts"), ("pistachio", "nuts"), ("tree nut", "nuts"), ("nut", "nuts"), ("nuts", "nuts"), ("sesame", "seeds"), ("seed", "seeds"), ("seeds", "seeds"), ("gluten", "gluten")):
        if any(label in allergy for allergy in allergy_set):
            allergy_set.add(tag)

    supported_food_directions = {
        "hemoglobin": "LOW", "ferritin": "LOW", "iron": "LOW",
        "b12": "LOW", "vitamin_d": "LOW", "folate": "LOW",
        "glucose": "HIGH", "hba1c": "HIGH", "ldl": "HIGH",
        "cholesterol": "HIGH", "triglycerides": "HIGH", "calcium": "LOW",
    }
    low_ferritin = "LOW" in statuses.get("ferritin", set())
    low_b12_folate = [
        key for key in ("b12", "folate")
        if "LOW" in statuses.get(key, set())
    ]

    cards = []
    for value in values:
        parameter = _parameter_for(value.get("test_name"))
        status = _status(value)
        if status not in {"LOW", "HIGH"} or value.get("result") in (None, ""):
            continue
        if not parameter:
            cards.append({
                "parameter": str(value.get("test_name") or "Unidentified parameter"),
                "result": str(value.get("result")), "unit": value.get("unit") or "",
                "reference_range": value.get("reference_range") or "Not supplied",
                "status": status,
                "explanation": "This extracted parameter is outside the supplied or reported reference range.",
                "nutrients": [], "foods": [], "fruits": [], "vegetables": [],
                "why": "No parameter-specific food correction is established here. A varied, balanced diet supports general health but is not a treatment for an unexplained abnormal result.",
                "nutritional_relevance": "The result alone does not identify a nutritional deficiency.",
                "guidance": "Discuss the result with a healthcare professional, who can interpret it in context.",
                "combined_analysis": [], "dietary_note": "", "overlap_note": "",
                "nutrient_benefits": [],
            })
            continue

        key = parameter["key"]
        expected_status = supported_food_directions.get(key)
        if expected_status and status != expected_status:
            parameter = {
                **parameter,
                "foods": [], "fruits": [], "vegetables": [], "nutrients": [],
                "why": f"Food-based correction is not established for a {status.lower()} {key.replace('_', ' ')} result.",
                "guidance": "Discuss this abnormal result with a healthcare professional; do not try to correct it with food or supplements alone.",
            }
        elif key in {"mcv", "mch", "mchc"} and status == "LOW":
            if low_ferritin:
                parameter = _with_nutrient_sources(
                    {
                        **parameter,
                        "why": (
                            "Low ferritin together with low red-cell indices can fit an "
                            "iron-related pattern. Food sources contribute dietary iron but are "
                            "not a diagnosis or treatment."
                        ),
                        "guidance": "Review the combined results with a healthcare professional. Do not start iron supplements without medical advice.",
                    },
                    ["ferritin"],
                )
            else:
                parameter = _general_balanced_options(parameter)
        elif key == "mcv" and status == "HIGH":
            if low_b12_folate:
                parameter = _with_nutrient_sources(
                    {
                        **parameter,
                        "why": (
                            "A high MCV with a low B12 or folate result may have a nutritional "
                            "association; the combination needs clinical interpretation."
                        ),
                        "guidance": "Discuss the results and treatment options with a healthcare professional; food alone may not correct a confirmed deficiency.",
                    },
                    low_b12_folate,
                )
            else:
                parameter = {
                    **parameter,
                    "why": (
                        "High MCV can have nutritional and non-nutritional causes. Without a "
                        "confirmed low B12 or folate result, the cause is uncertain and "
                        "specific food advice is not appropriate."
                    ),
                    "guidance": "Discuss evaluation with a healthcare professional before changing diet or taking supplements.",
                }
        elif key in {"rbc", "hematocrit"}:
            if status == "LOW" and low_ferritin:
                parameter = _with_nutrient_sources(parameter, ["ferritin"])
            elif status == "LOW" and low_b12_folate:
                parameter = _with_nutrient_sources(parameter, low_b12_folate)
            else:
                parameter = _general_balanced_options(parameter)
        elif key in {"wbc", "platelets"}:
            parameter = _general_balanced_options(parameter)
        elif key == "mch" and status == "HIGH":
            parameter = {
                **parameter,
                "why": (
                    "High MCH is interpreted with MCV and the rest of the blood count. It does "
                    "not by itself identify a nutritional deficiency or an appropriate food change."
                ),
                "guidance": "Discuss the result and further evaluation with a healthcare professional.",
            }
        elif key == "rdw" and status == "LOW":
            parameter = {
                **parameter,
                "why": "A low RDW is generally less specific; it does not identify a nutritional deficiency or a food-based correction.",
                "guidance": "Discuss the result with a healthcare professional if it is flagged or occurs with other abnormal blood-count results.",
            }
        elif key == "hemoglobin" and status == "LOW":
            if low_ferritin:
                parameter = _with_nutrient_sources(parameter, ["ferritin"])
            elif low_b12_folate:
                parameter = _with_nutrient_sources(parameter, low_b12_folate)
            else:
                parameter = {
                    **_general_balanced_options(parameter),
                    "why": (
                        "Low hemoglobin can have nutritional and non-nutritional causes. The "
                        "available results do not establish a specific nutrient deficiency. "
                        "These are general balanced-food options, not a correction for the result."
                    ),
                    "guidance": "Discuss the full blood count and iron studies with a healthcare professional before making targeted dietary changes or taking supplements.",
                }
        elif key == "iron" and status == "LOW":
            if low_ferritin:
                parameter = _with_nutrient_sources(parameter, ["ferritin"])
            else:
                parameter = _general_balanced_options(parameter)
                parameter["why"] = (
                    "A low serum iron result alone does not establish iron deficiency. "
                    "These are general balanced-food options, not iron treatment."
                )
        elif key == "rdw":
            parameter = {
                **parameter,
                "foods": [], "fruits": [], "vegetables": [], "nutrients": [],
            }

        attached_patterns = [
            pattern["explanation"] for pattern in patterns if key in pattern["parameters"]
        ]
        food_groups = {
            "foods": _food_items(parameter["foods"], diet, allergy_set, avoid_set),
            "fruits": _food_items(parameter["fruits"], diet, allergy_set, avoid_set),
            "vegetables": _food_items(parameter["vegetables"], diet, allergy_set, avoid_set),
        }
        preference_declared = bool(allergies or avoids or diet != "general")
        has_catalog_foods = any(parameter[group] for group in ("foods", "fruits", "vegetables"))
        has_filtered_foods = any(food_groups[group] for group in food_groups)
        if preference_declared and has_catalog_foods and not has_filtered_foods:
            dietary_note = (
                "No listed foods match the selected preferences or restrictions. They have not "
                "been overridden; ask a healthcare professional or dietitian for safe alternatives."
            )
        elif preference_declared and has_catalog_foods:
            dietary_note = "Some food options were omitted to respect your declared preferences or restrictions."
        else:
            dietary_note = ""
        cards.append({
            "parameter": str(value.get("test_name")), "result": str(value.get("result")),
            "unit": value.get("unit") or "",
            "reference_range": value.get("reference_range") or "Not supplied",
            "status": status, "explanation": parameter["explanation"],
            "nutrients": parameter["nutrients"], **food_groups,
            "why": parameter["why"], "nutritional_relevance": parameter["why"],
            "possible_nutritional_factors": parameter["why"],
            "nutrient_benefits": _nutrient_benefits(parameter["nutrients"]),
            "guidance": parameter["guidance"],
            "combined_analysis": attached_patterns,
            "dietary_note": dietary_note, "overlap_note": "",
        })
    return {
        "cards": cards,
        "combined_analysis": patterns,
        "disclaimer": DISCLAIMER if cards else MEDICAL_DISCLAIMER,
    }
