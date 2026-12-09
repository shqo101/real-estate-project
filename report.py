"""
Arabic PDF valuation report / تقرير تقييم إيجار بصيغة PDF
Uses fpdf2 with HarfBuzz text shaping so Arabic letters join and read right-to-left.
"""
from datetime import date
from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace

FONTS = Path(__file__).parent / "assets" / "fonts"
BLUE, DARK, GREY, LIGHT = (37, 99, 235), (30, 41, 59), (100, 116, 139), (241, 245, 249)
GREEN, RED = (16, 150, 110), (220, 60, 60)


def _f(x):
    return f"{x:,.0f}"


class Report(FPDF):
    def header(self):
        self.set_fill_color(*BLUE)
        self.rect(0, 0, 210, 4, "F")

    def footer(self):
        self.set_y(-14)
        self.set_font("plex", size=8)
        self.set_text_color(*GREY)
        self.cell(0, 6, f"تقدير آلي بنموذج تعلم آلة مبني على بيانات إعلانات، ولا يغني عن تقييم عقاري معتمد · صفحة {self.page_no()}",
                  align="C")


def _title(pdf, text):
    pdf.ln(3)
    pdf.set_font("plex", "B", 12.5)
    pdf.set_text_color(*DARK)
    pdf.cell(0, 8, text, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*BLUE)
    pdf.set_line_width(.6)
    pdf.line(pdf.w - pdf.r_margin - 18, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2)


def _table(pdf, header, rows, widths):
    pdf.set_font("plex", size=9.5)
    pdf.set_text_color(*DARK)
    pdf.set_fill_color(*LIGHT)
    pdf.set_draw_color(220, 226, 234)
    pdf.set_line_width(.2)
    head = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=BLUE)
    with pdf.table(col_widths=widths, text_align="RIGHT", headings_style=head, line_height=5.6,
                   cell_fill_color=LIGHT, cell_fill_mode="ROWS", borders_layout="HORIZONTAL_LINES",
                   padding=(.6, 2)) as t:
        for r in [header] + rows:
            row = t.row()
            for c in r[::-1]:          # right-to-left column order
                row.cell(str(c))


def build_report(villa, labels, pred, low, high, steps=None, base=None, similar=None, asked=None, verdict=None,
                 model_name="XGBoost", mape=None, note=None):
    pdf = Report(format="A4")
    pdf.set_margins(15, 11, 15)
    pdf.set_auto_page_break(True, 16)
    pdf.add_font("plex", "", str(FONTS / "IBMPlexSansArabic-Regular.ttf"))
    pdf.add_font("plex", "B", str(FONTS / "IBMPlexSansArabic-Bold.ttf"))
    pdf.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="ara")
    pdf.add_page()

    # ---- heading
    pdf.set_font("plex", "B", 20)
    pdf.set_text_color(*DARK)
    pdf.cell(0, 12, "تقرير تقييم إيجار فلة", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("plex", size=10)
    pdf.set_text_color(*GREY)
    pdf.cell(0, 6, f"{villa['district']}، {villa['city']} · {date.today():%Y-%m-%d} · نموذج {model_name}",
             align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ---- result box
    y = pdf.get_y()
    pdf.set_fill_color(235, 242, 255)
    pdf.set_draw_color(*BLUE)
    pdf.set_line_width(.4)
    pdf.rect(15, y, 180, 36 if asked else 30, "DF", round_corners=True, corner_radius=3)
    pdf.set_xy(20, y + 4)
    pdf.set_font("plex", size=10)
    pdf.set_text_color(*GREY)
    pdf.cell(170, 6, "الإيجار السنوي المتوقع" + (f" · {note}" if note else ""), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(20)
    pdf.set_font("plex", "B", 22)
    pdf.set_text_color(*BLUE)
    pdf.cell(170, 11, f"{_f(pred)} ريال", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(20)
    pdf.set_font("plex", size=10)
    pdf.set_text_color(*DARK)
    pdf.cell(170, 6, f"النطاق المرجح {_f(low)} - {_f(high)} ريال · شهرياً {_f(pred / 12)} ريال · "
                     f"سعر المتر {_f(pred / villa['area'])} ريال", align="R", new_x="LMARGIN", new_y="NEXT")
    if asked:
        diff = asked / pred - 1
        word = "أعلى" if diff > 0 else "أقل"
        color = RED if verdict == "السعر مرتفع" else GREEN if verdict == "فرصة جيدة" else BLUE
        pdf.set_x(20)
        pdf.set_font("plex", "B", 10.5)
        pdf.set_text_color(*color)
        pdf.cell(170, 7, f"{verdict}: السعر المطلوب {_f(asked)} ريال، {word} من المتوقع بنسبة {abs(diff):.0%}",
                 align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(y + (36 if asked else 30) + 3)

    # ---- specs
    _title(pdf, "مواصفات الفلة")
    specs = [("المدينة", villa["city"]), ("الحي", villa["district"]), ("الواجهة", villa["front"]),
             ("المساحة", f"{villa['area']} م²"), ("عمر العقار", f"{villa['age']} سنة"),
             ("غرف النوم", villa["bedrooms"]), ("دورات المياه", villa["bathrooms"]), ("الصالات", villa["livingrooms"])]
    am = [labels.get(k, k) for k, v in villa.items() if v == 1 and k not in ("kitchen",)
          and k not in ("bedrooms", "bathrooms", "livingrooms", "age", "area")]
    rows = [[a, str(b), c, str(d)] for (a, b), (c, d) in zip(specs[0::2], specs[1::2])]
    _table(pdf, ["الخاصية", "القيمة", "الخاصية", "القيمة"], rows, (30, 60, 30, 60))
    pdf.ln(2)
    pdf.set_font("plex", "B", 9.5)
    pdf.set_text_color(*DARK)
    pdf.multi_cell(0, 6, "المزايا: " + ("، ".join(am) if am else "لا يوجد"), align="R",
                   new_x="LMARGIN", new_y="NEXT")

    # ---- SHAP drivers
    if steps:
        _title(pdf, "ليش هذا السعر؟ أهم العوامل (تحليل SHAP)")
        pdf.set_font("plex", size=9)
        pdf.set_text_color(*GREY)
        pdf.multi_cell(0, 5, f"يبدأ التحليل من متوسط السوق ({_f(base)} ريال)، ثم يوضح كم رفع أو خفّض كل عامل "
                             "الإيجار حتى الوصول إلى التوقع النهائي.", align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
        top = max(abs(d) for _, d in steps) or 1
        for f, d in steps:
            name = "عوامل أخرى" if f == "_rest" else labels.get(f, f)
            yy = pdf.get_y()
            pdf.set_font("plex", size=9.5)
            pdf.set_text_color(*DARK)
            pdf.set_xy(150, yy)
            pdf.cell(45, 5.8, name, align="R")
            w = 55 * abs(d) / top
            pdf.set_fill_color(*(GREEN if d > 0 else RED))
            mid = 95
            if d > 0:
                pdf.rect(mid, yy + 1.1, w, 3.6, "F")
            else:
                pdf.rect(mid - w, yy + 1.1, w, 3.6, "F")
            pdf.set_xy(15, yy)
            pdf.set_text_color(*(GREEN if d > 0 else RED))
            pdf.set_text_shaping(use_shaping_engine=True, direction="ltr")
            pdf.cell(25, 5.8, f"{d:+,.0f}", align="L")
            pdf.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="ara")
            pdf.set_y(yy + 5.8)
        pdf.set_draw_color(*GREY)
        pdf.line(95, pdf.get_y() - 5.8 * len(steps), 95, pdf.get_y())

    # ---- similar
    if similar is not None and len(similar):
        _title(pdf, "فلل مشابهة من السوق")
        rows = [[r["district"], f"{r['area']:,.0f}", int(r["bedrooms"]), int(r["age"]), _f(r["price"])]
                for _, r in similar.head(5).iterrows()]
        _table(pdf, ["الحي", "المساحة (م²)", "غرف النوم", "العمر", "الإيجار (ريال)"], rows, (50, 30, 30, 25, 45))

    # ---- method note
    _title(pdf, "عن التقدير")
    pdf.set_font("plex", size=9)
    pdf.set_text_color(*DARK)
    note = (f"نموذج {model_name} مدرّب على 1,416 إعلان فلة في الرياض وجدة والدمام والخبر (بيانات عقار، Kaggle). "
            f"النطاق يغطي 80% من أخطاء النموذج")
    if mape:
        note += f"، ومتوسط نسبة الخطأ {mape}%"
    pdf.multi_cell(0, 5.5, note + ".", align="R")
    return bytes(pdf.output())
