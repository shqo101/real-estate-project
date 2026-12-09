"""Unit tests for the Arabic ad parser. Run: python -m pytest tests -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ad_parser import normalize, parse_rules, text_flags  # noqa: E402

DISTRICTS = {"الرياض": ["حي الملقا", "حي النرجس"], "جدة": ["حي الشاطئ"]}


def test_normalize_digits_and_letters():
    assert normalize("المساحة ٤٠٠م") == "المساحه 400 م"
    assert normalize("للإيجاااار") == "للايجار"


def test_rooms_are_summed_across_floors():
    p = parse_rules("الأرضي غرفة نوم ودورة مياه، الأول 4 غرف نوم و 3 دورات مياه")
    assert p["bathrooms"] == 4


def test_negation_is_respected():
    p = parse_rules("فيلا بدون مسبح، لا يوجد مصعد، مكيفات سبليت")
    assert p["pool"] == 0 and p["elevator"] == 0 and p["ac"] == 1


def test_district_city_price_area():
    p = parse_rules("فيلا في حي الملقا مساحة 450م الإيجار 120 ألف", DISTRICTS)
    assert p["city"] == "الرياض" and p["district"] == "حي الملقا"
    assert p["area"] == 450 and p["price"] == 120000


def test_text_flags():
    f = text_flags("فيلا جديدة لم تسكن تشطيب فاخر مع ملحق")
    assert f["new_build"] == 1 and f["luxury"] == 1 and f["annex"] == 1 and f["corner"] == 0
