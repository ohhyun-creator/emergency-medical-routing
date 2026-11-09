"""Field labels transcribed from the repository's NMC OpenAPI V13 PDF.

Page numbers are PDF page numbers (also the printed numbers). These definitions
describe reported resources, never actual patient acceptance or medical advice.
"""

GUIDE_FILE = "NIA-IFT-OpenAPI활용가이드-01.국립중앙의료원-응급의료정보조회서비스_V13.pdf"

# source field: (stable output key, official label, PDF page)
COUNT_FIELDS = {
    "hvec": ("emergency_beds", "일반(응급실 일반병상)", 15),
    "hvicc": ("icu_beds", "[중환자실] 일반", 15),
    "hvoc": ("operating_rooms", "[기타] 수술실", 15),
    "hvcc": ("neurology_icu_beds", "[중환자실] 신경과", 15),
    "hvncc": ("neonatal_icu_beds", "[중환자실] 신생아", 15),
    "hvccc": ("thoracic_surgery_icu_beds", "[중환자실] 흉부외과", 15),
    "hvgc": ("general_inpatient_beds", "[입원실] 일반", 15),
    "hv2": ("internal_medicine_icu_beds", "[중환자실] 내과", 15),
    "hv3": ("surgical_icu_beds", "[중환자실] 외과", 15),
    "hv4": ("orthopedic_inpatient_beds", "외과입원실(정형외과)", 15),
    "hv6": ("neurosurgery_icu_beds", "[중환자실] 신경외과", 15),
    "hv8": ("burn_icu_beds", "[중환자실] 화상", 15),
    "hv9": ("trauma_icu_beds", "[중환자실] 외상", 15),
    "hv13": ("isolation_negative_pressure_beds", "격리진료구역 음압격리병상", 15),
    "hv14": ("isolation_general_beds", "격리진료구역 일반격리병상", 16),
    "hv15": ("pediatric_negative_pressure_beds", "소아음압격리", 16),
    "hv16": ("pediatric_isolation_beds", "소아일반격리", 16),
    "hv17": ("emergency_icu_negative_pressure_beds", "[응급전용] 중환자실 음압격리", 16),
    "hv18": ("emergency_icu_isolation_beds", "[응급전용] 중환자실 일반격리", 16),
    "hv19": ("emergency_inpatient_negative_pressure_beds", "[응급전용] 입원실 음압격리", 16),
    "hv21": ("emergency_inpatient_isolation_beds", "[응급전용] 입원실 일반격리", 16),
    "hv22": ("infectious_disease_icu_beds", "감염병 전담병상 중환자실", 16),
    "hv23": ("infectious_disease_icu_negative_pressure_beds", "감염병 전담병상 중환자실 내 음압격리병상", 16),
    "hv24": ("infection_severe_beds", "[감염] 중증 병상", 16),
    "hv25": ("infection_semi_severe_beds", "[감염] 준-중증 병상", 16),
    "hv26": ("infection_moderate_beds", "[감염] 중등증 병상", 16),
    "hv27": ("cohort_isolation_beds", "코호트 격리", 16),
    "hv28": ("pediatric_beds", "소아", 16),
    "hv29": ("emergency_negative_pressure_beds", "응급실 음압 격리 병상", 16),
    "hv30": ("emergency_isolation_beds", "응급실 일반 격리 병상", 16),
    "hv31": ("emergency_icu_beds", "[응급전용] 중환자실", 16),
    "hv32": ("pediatric_icu_beds", "[중환자실] 소아", 16),
    "hv33": ("emergency_pediatric_icu_beds", "[응급전용] 소아중환자실", 16),
    "hv34": ("cardiology_icu_beds", "[중환자실] 심장내과", 16),
    "hv35": ("negative_pressure_icu_beds", "[중환자실] 음압격리", 16),
    "hv36": ("emergency_inpatient_beds", "[응급전용] 입원실", 16),
    "hv37": ("emergency_pediatric_inpatient_beds", "[응급전용] 소아입원실", 16),
    "hv38": ("trauma_inpatient_beds", "[입원실] 외상전용", 16),
    "hv39": ("trauma_operating_rooms", "[기타] 외상전용 수술실", 16),
    "hv40": ("psychiatric_closed_ward_beds", "[입원실] 정신과 폐쇄병동", 16),
    "hv41": ("negative_pressure_inpatient_beds", "[입원실] 음압격리", 16),
    "hv42": ("delivery_rooms", "[기타] 분만실", 16),
    "hv43": ("burn_treatment_rooms", "[기타] 화상전용처치실", 16),
    "hv60": ("trauma_resuscitation_rooms", "외상소생실", 16),
    "hv61": ("trauma_care_areas", "외상환자진료구역", 16),
}

# V13 calls these *_기준. Never substitute them for current resource counts.
_BASELINE_LABELS = {
    1: "일반", 2: "소아", 3: "응급실 음압 격리 병상", 4: "응급실 일반 격리 병상",
    5: "[응급전용] 중환자실", 6: "[중환자실] 내과", 7: "[중환자실] 외과",
    8: "[중환자실] 신생아", 9: "[중환자실] 소아", 10: "[응급전용] 소아중환자실",
    11: "[중환자실] 신경과", 12: "[중환자실] 신경외과", 13: "[중환자실] 화상",
    14: "[중환자실] 외상", 15: "[중환자실] 심장내과", 16: "[중환자실] 흉부외과",
    17: "[중환자실] 일반", 18: "[중환자실] 음압격리", 19: "[응급전용] 입원실",
    20: "[응급전용] 소아입원실", 21: "[입원실] 외상전용", 22: "[기타] 수술실",
    23: "[기타] 외상전용 수술실", 24: "[입원실] 정신과 폐쇄병동", 25: "[입원실] 음압격리",
    26: "[기타] 분만실", 27: "CT", 28: "MRI", 29: "혈관촬영기",
    30: "인공호흡기 일반", 31: "인공호흡기 조산아", 32: "인큐베이터", 33: "CRRT",
    34: "ECMO", 35: "중심체온조절유도기", 36: "[기타] 화상전용처치실",
    37: "고압산소치료기", 38: "[입원실] 일반",
    46: "격리진료구역 음압격리", 47: "격리진료구역 일반격리", 48: "소아음압격리",
    49: "소아일반격리", 50: "[응급전용] 중환자실 음압격리",
    51: "[응급전용] 중환자실 일반격리", 52: "[응급전용] 입원실 음압격리",
    53: "[응급전용] 입원실 일반격리", 54: "감염병 전담병상 중환자실",
    55: "감염병 전담병상 중환자실 내 음압격리병상", 56: "[감염] 중증 병상",
    57: "[감염] 준-중증 병상", 58: "[감염] 중등증 병상", 59: "코호트 격리",
    60: "외상소생실", 61: "외상환자진료구역",
}
BASELINE_FIELDS = {
    f"hvs{n:02d}": (label + "_기준", 16 if n <= 14 else 17)
    for n, label in _BASELINE_LABELS.items()
}

_SEVERE_LABELS = [
    "[재관류중재술] 심근경색", "[재관류중재술] 뇌경색",
    "[뇌출혈수술] 거미막하출혈", "[뇌출혈수술] 거미막하출혈 외",
    "[대동맥응급] 흉부", "[대동맥응급] 복부", "[담낭담관질환] 담낭질환",
    "[담낭담관질환] 담도포함질환", "[복부응급수술] 비외상", "[장중첩/폐색] 영유아",
    "[응급내시경] 성인 위장관", "[응급내시경] 영유아 위장관",
    "[응급내시경] 성인 기관지", "[응급내시경] 영유아 기관지",
    "[저체중출생아] 집중치료", "[산부인과응급] 분만", "[산부인과응급] 산과수술",
    "[산부인과응급] 부인과수술", "[중증화상] 전문치료", "[사지접합] 수족지접합",
    "[사지접합] 수족지접합 외", "[응급투석] HD", "[응급투석] CRRT",
    "[정신과적응급] 폐쇄병동입원", "[안과적수술] 응급",
    "[영상의학혈관중재] 성인", "[영상의학혈관중재] 영유아",
    "응급실(Emergency gate keeper)",
]
SEVERE_FIELDS = {
    f"MKioskTy{n}": (label, 21 if n <= 4 or n == 28 else 22)
    for n, label in enumerate(_SEVERE_LABELS, 1)
}
SEVERE_MESSAGE_FIELDS = {f"MKioskTy{n}Msg" for n in (10, 12, 14, 15, 27)}


def definition(field, label, page):
    return {
        "source_field": field,
        "label": label,
        "definition_status": "verified_v13",
        "definition_source": {"file": GUIDE_FILE, "pdf_page": page},
    }
