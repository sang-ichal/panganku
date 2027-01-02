"""Dependency-free XLSX and PDF report exports with a summary chart."""
from io import BytesIO
import math
from typing import Any
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile


def _column_name(index: int) -> str:
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def build_xlsx(
    headers: list[str],
    rows: list[list[Any]],
    chart_title: str,
    chart_value_column: int,
) -> bytes:
    """Create an Office Open XML workbook with a formatted table and bar chart."""
    last_row = len(rows) + 1
    sheet_rows = []
    for row_number, row in enumerate([headers, *rows], start=1):
        cells = []
        for column_number, value in enumerate(row, start=1):
            address = f"{_column_name(column_number)}{row_number}"
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                cells.append(f'<c r="{address}" s="2"><v>{value}</v></c>')
            else:
                text = escape("" if value is None else str(value))
                style = ' s="1"' if row_number == 1 else ""
                cells.append(f'<c r="{address}" t="inlineStr"{style}><is><t>{text}</t></is></c>')
        sheet_rows.append(f'<row r="{row_number}">{"".join(cells)}</row>')

    chart_col = _column_name(chart_value_column + 1)
    category_formula = f"Summary!$A$2:$A${max(2, last_row)}"
    value_formula = f"Summary!${chart_col}$2:${chart_col}${max(2, last_row)}"
    series_formula = f"Summary!${chart_col}$1"
    chart_xml = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
<c:chart><c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="id-ID" sz="1400" b="1"/><a:t>{escape(chart_title)}</a:t></a:r><a:endParaRPr lang="id-ID"/></a:p></c:rich></c:tx></c:title>
<c:plotArea><c:layout/><c:barChart><c:barDir val="col"/><c:grouping val="clustered"/><c:varyColors val="0"/>
<c:ser><c:idx val="0"/><c:order val="0"/><c:tx><c:strRef><c:f>{series_formula}</c:f></c:strRef></c:tx>
<c:spPr><a:solidFill><a:srgbClr val="BEF264"/></a:solidFill><a:ln><a:noFill/></a:ln></c:spPr>
<c:cat><c:strRef><c:f>{category_formula}</c:f></c:strRef></c:cat><c:val><c:numRef><c:f>{value_formula}</c:f></c:numRef></c:val></c:ser>
<c:axId val="123456"/><c:axId val="123457"/></c:barChart>
<c:catAx><c:axId val="123456"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:axPos val="b"/><c:crossAx val="123457"/><c:crosses val="autoZero"/></c:catAx>
<c:valAx><c:axId val="123457"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:axPos val="l"/><c:crossAx val="123456"/><c:crosses val="autoZero"/></c:valAx>
</c:plotArea><c:plotVisOnly val="1"/></c:chart></c:chartSpace>'''
    parts = {
        "[Content_Types].xml": '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
<Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>
<Override PartName="/xl/charts/chart1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>
</Types>''',
        "_rels/.rels": '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>''',
        "xl/workbook.xml": '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="Summary" sheetId="1" r:id="rId1"/></sheets></workbook>''',
        "xl/_rels/workbook.xml.rels": '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>''',
        "xl/styles.xml": '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="2"><font><sz val="11"/><name val="Aptos"/></font><font><b/><color rgb="FF17382D"/><sz val="11"/><name val="Aptos"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFBEF264"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/><xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>
</styleSheet>''',
        "xl/worksheets/sheet1.xml": f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>
<sheetData>{"".join(sheet_rows)}</sheetData><autoFilter ref="A1:{_column_name(len(headers))}{last_row}"/>
<drawing r:id="rId1"/></worksheet>''',
        "xl/worksheets/_rels/sheet1.xml.rels": '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawing1.xml"/>
</Relationships>''',
        "xl/drawings/drawing1.xml": '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<xdr:twoCellAnchor><xdr:from><xdr:col>0</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>1</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:to><xdr:col>8</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>20</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>
<xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="2" name="Summary chart"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm>
<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rId1"/></a:graphicData></a:graphic>
</xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor></xdr:wsDr>''',
        "xl/drawings/_rels/drawing1.xml.rels": '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart" Target="../charts/chart1.xml"/>
</Relationships>''',
        "xl/charts/chart1.xml": chart_xml,
    }
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as workbook:
        for filename, content in parts.items():
            workbook.writestr(filename, content.encode("utf-8"))
    return output.getvalue()


def build_pdf(
    headers: list[str],
    rows: list[list[Any]],
    title: str,
    chart_value_column: int,
    *,
    subtitle: str = "",
    generated_at: str = "",
    summary: list[tuple[str, str]] | None = None,
    chart_series: list[tuple[str, tuple[float, float, float]]] | None = None,
    chart_data: list[tuple[str, list[float]]] | None = None,
    breakdown_title: str = "Rincian",
    breakdown: list[tuple[str, float]] | None = None,
    breakdown_format: str = "currency",
    column_widths: list[float] | None = None,
    numeric_columns: set[int] | None = None,
    footer_note: str = "",
) -> bytes:
    """Create a professional multipage financial report with vector charts and tables."""
    page_width, page_height = 842.0, 595.0
    margin, content_width = 24.0, 794.0
    row_height = 18.0
    first_table_top, continuation_table_top = 247.0, 490.0
    first_page_rows = int((first_table_top - 24 - 32) // row_height)
    continuation_page_rows = int((continuation_table_top - 24 - 32) // row_height)
    extra_rows = max(0, len(rows) - first_page_rows)
    page_count = 1 + math.ceil(extra_rows / continuation_page_rows)
    widths = column_widths or [content_width / max(1, len(headers))] * len(headers)
    if len(widths) != len(headers) or not math.isclose(sum(widths), content_width, abs_tol=1):
        raise ValueError("PDF column widths must match the headers and fit the page.")
    numeric_columns = numeric_columns or set()
    summary = summary or []
    breakdown = breakdown or []
    if chart_series is None:
        chart_series = [(title, (0.24, 0.49, 0.35))]
    if chart_data is None:
        chart_data = [
            (str(row[0]) if row else "", [float(row[chart_value_column] or 0)])
            for row in rows[:6]
            if chart_value_column < len(row)
        ]
    chart_data = [
        (label, [value if math.isfinite(value) else 0.0 for value in values[:len(chart_series)]])
        for label, values in chart_data[:6]
    ]

    def safe_text(value: Any) -> str:
        raw = str(value if value is not None else "")
        raw = raw.replace("\r", " ").replace("\n", " ")
        raw = raw.replace("\u2013", "-").replace("\u2014", "-").replace("\u2022", "|")
        raw = raw.replace("\u00a0", " ")
        return raw.encode("latin-1", "replace").decode("latin-1").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    def pdf_text(
        commands: list[str],
        x: float,
        y: float,
        value: Any,
        size: float = 8,
        *,
        bold: bool = False,
        color: tuple[float, float, float] = (0.12, 0.22, 0.27),
        align: str = "left",
    ) -> None:
        label = safe_text(value)
        estimated_width = len(label) * size * (0.54 if bold else 0.5)
        if align == "right":
            x -= estimated_width
        elif align == "center":
            x -= estimated_width / 2
        commands.append(f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg")
        commands.append(f"BT /{'F2' if bold else 'F1'} {size:.1f} Tf {x:.2f} {y:.2f} Td ({label}) Tj ET")

    def fill_rect(
        commands: list[str],
        x: float,
        y: float,
        width: float,
        height: float,
        color: tuple[float, float, float],
    ) -> None:
        commands.append(f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg {x:.2f} {y:.2f} {width:.2f} {height:.2f} re f")

    def outline_rect(
        commands: list[str],
        x: float,
        y: float,
        width: float,
        height: float,
        color: tuple[float, float, float] = (0.83, 0.88, 0.84),
    ) -> None:
        commands.append(f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG 0.6 w {x:.2f} {y:.2f} {width:.2f} {height:.2f} re S")

    def clipped_text(
        commands: list[str],
        x: float,
        y: float,
        width: float,
        height: float,
        value: Any,
        size: float = 6.4,
        *,
        bold: bool = False,
        color: tuple[float, float, float] = (0.15, 0.24, 0.28),
        align: str = "left",
    ) -> None:
        label = safe_text(value)
        estimated_width = len(label) * size * (0.54 if bold else 0.5)
        text_x = x + 4
        if align == "right":
            text_x = x + width - estimated_width - 4
        elif align == "center":
            text_x = x + (width - estimated_width) / 2
        commands.append(f"q {x:.2f} {y:.2f} {width:.2f} {height:.2f} re W n")
        pdf_text(commands, text_x, y + (height - size) / 2 + 1, label, size, bold=bold, color=color)
        commands.append("Q")

    def compact_value(value: float, mode: str) -> str:
        if mode == "count":
            return str(int(value))
        absolute = abs(value)
        if absolute >= 1_000_000_000:
            return f"Rp {value / 1_000_000_000:.1f} M"
        if absolute >= 1_000_000:
            return f"Rp {value / 1_000_000:.1f} jt"
        if absolute >= 10_000:
            return f"Rp {value / 1_000:.0f} rb"
        return f"Rp {value:,.0f}".replace(",", ".")

    def draw_header(commands: list[str], page_number: int) -> None:
        fill_rect(commands, margin, 525, content_width, 45, (0.09, 0.25, 0.31))
        pdf_text(commands, 37, 550, "PANGANKU  /  " + title.upper(), 13.5, bold=True, color=(1, 1, 1))
        if subtitle:
            subtitle_text = subtitle if len(subtitle) <= 135 else subtitle[:132] + "..."
            pdf_text(commands, 37, 534, subtitle_text, 7.5, color=(0.86, 0.93, 0.90))
        if generated_at:
            pdf_text(commands, 805, 550, generated_at, 7, color=(0.91, 0.95, 0.91), align="right")
        if page_number > 1:
            pdf_text(commands, 805, 534, "LANJUTAN", 7, bold=True, color=(0.91, 0.95, 0.91), align="right")

    def draw_summary(commands: list[str]) -> None:
        if not summary:
            return
        gap = 8.0
        card_width = (content_width - gap * (len(summary) - 1)) / len(summary)
        for index, (label, value) in enumerate(summary):
            x = margin + index * (card_width + gap)
            fill_rect(commands, x, 459, card_width, 54, (0.96, 0.98, 0.94))
            outline_rect(commands, x, 459, card_width, 54)
            pdf_text(commands, x + 10, 496, label.upper(), 6.5, bold=True, color=(0.30, 0.40, 0.41))
            value_size = 12 if len(value) <= 19 else 10
            pdf_text(commands, x + 10, 474, value, value_size, bold=True, color=(0.09, 0.25, 0.31))

    def draw_charts(commands: list[str]) -> None:
        left_x, chart_y, left_width, panel_height = margin, 302.0, 510.0, 143.0
        right_x, right_width = 546.0, 272.0
        panel_color = (0.97, 0.985, 0.96)
        for x, width in [(left_x, left_width), (right_x, right_width)]:
            fill_rect(commands, x, chart_y, width, panel_height, panel_color)
            outline_rect(commands, x, chart_y, width, panel_height)

        pdf_text(commands, left_x + 12, 428, "PERBANDINGAN KEUANGAN", 8, bold=True)
        if not chart_data:
            pdf_text(commands, left_x + 12, 382, "Belum ada data untuk ditampilkan.", 8, color=(0.38, 0.47, 0.49))
        else:
            legend_x = left_x + 150
            for index, (label, color) in enumerate(chart_series):
                x = legend_x + index * 106
                fill_rect(commands, x, 414, 7, 7, color)
                pdf_text(commands, x + 11, 414, label, 6.5, color=(0.32, 0.41, 0.42))
            max_value = max((abs(value) for _, values in chart_data for value in values), default=1.0) or 1.0
            bar_x, bar_width = left_x + 142, 300.0
            for tick in range(4):
                grid_x = bar_x + bar_width * tick / 3
                commands.append(f"0.82 0.87 0.84 RG 0.4 w {grid_x:.2f} 315 m {grid_x:.2f} 407 l S")
            group_step = min(15.0, 88.0 / max(1, len(chart_data)))
            for row_index, (label, values) in enumerate(chart_data):
                top = 402.0 - row_index * group_step
                display_label = label if len(label) <= 38 else label[:35] + "..."
                pdf_text(commands, left_x + 10, top - 2, display_label, 6.3, color=(0.18, 0.30, 0.33))
                series_count = max(1, len(chart_series))
                bar_height = min(4.0, (group_step - 2) / series_count)
                for series_index, value in enumerate(values):
                    color = chart_series[series_index][1]
                    y = top - series_index * (bar_height + 1.2)
                    width = bar_width * min(1.0, abs(value) / max_value)
                    fill_rect(commands, bar_x, y, max(1.0, width), bar_height, color)
            pdf_text(commands, bar_x, 309, "0", 5.8, color=(0.4, 0.48, 0.49))
            pdf_text(commands, bar_x + bar_width / 3, 309, compact_value(max_value / 3, "currency"), 5.8, color=(0.4, 0.48, 0.49), align="center")
            pdf_text(commands, bar_x + bar_width, 309, compact_value(max_value, "currency"), 5.8, color=(0.4, 0.48, 0.49), align="right")
            if len(rows) > len(chart_data):
                pdf_text(commands, left_x + 12, 307, f"Grafik menampilkan {len(chart_data)} data teratas; tabel memuat seluruh data.", 5.8, color=(0.38, 0.47, 0.49))

        pdf_text(commands, right_x + 12, 428, breakdown_title.upper(), 8, bold=True)
        if not breakdown:
            pdf_text(commands, right_x + 12, 382, "Belum ada rincian.", 7, color=(0.38, 0.47, 0.49))
            return
        max_amount = max((abs(value) for _, value in breakdown[:6]), default=1.0) or 1.0
        for index, (label, value) in enumerate(breakdown[:6]):
            y = 407 - index * 16
            display_label = label if len(label) <= 19 else label[:17] + ".."
            pdf_text(commands, right_x + 12, y, display_label, 6.1, color=(0.19, 0.30, 0.32))
            fill_rect(commands, right_x + 126, y - 1, 75 * min(1.0, abs(value) / max_amount), 5, (0.45, 0.70, 0.42))
            value_text = compact_value(value, breakdown_format)
            pdf_text(commands, right_x + right_width - 10, y, value_text, 5.9, color=(0.24, 0.35, 0.36), align="right")
        if len(breakdown) > 6:
            pdf_text(commands, right_x + 12, 311, f"Menampilkan 6 dari {len(breakdown)} kategori.", 5.8, color=(0.38, 0.47, 0.49))

    def draw_table(commands: list[str], chunk: list[list[Any]], top: float, row_offset: int) -> None:
        header_height = 24.0
        fill_rect(commands, margin, top - header_height, content_width, header_height, (0.09, 0.25, 0.31))
        x = margin
        for column_index, (header, width) in enumerate(zip(headers, widths)):
            clipped_text(
                commands,
                x,
                top - header_height,
                width,
                header_height,
                header,
                6.1,
                bold=True,
                color=(1, 1, 1),
            )
            x += width

        for row_index, row in enumerate(chunk):
            bottom = top - header_height - (row_index + 1) * row_height
            fill_rect(
                commands,
                margin,
                bottom,
                content_width,
                row_height,
                (0.96, 0.975, 0.95) if (row_offset + row_index) % 2 == 0 else (1, 1, 1),
            )
            x = margin
            for column_index, width in enumerate(widths):
                value = row[column_index] if column_index < len(row) else ""
                clipped_text(
                    commands,
                    x,
                    bottom,
                    width,
                    row_height,
                    value,
                    6.2,
                    bold=column_index == 0,
                    align="right" if column_index in numeric_columns else "left",
                )
                commands.append(f"0.86 0.89 0.86 RG 0.35 w {x + width:.2f} {bottom:.2f} m {x + width:.2f} {bottom + row_height:.2f} l S")
                x += width
            commands.append(f"0.86 0.89 0.86 RG 0.35 w {margin:.2f} {bottom:.2f} m {margin + content_width:.2f} {bottom:.2f} l S")

    def draw_footer(commands: list[str], page_number: int) -> None:
        commands.append("0.82 0.87 0.84 RG 0.5 w 24 25 m 818 25 l S")
        if footer_note:
            note = footer_note if len(footer_note) <= 112 else footer_note[:109] + "..."
            pdf_text(commands, margin, 13, note, 5.8, color=(0.39, 0.47, 0.48))
        pdf_text(commands, 818, 13, f"Halaman {page_number} dari {page_count}", 6.2, color=(0.25, 0.36, 0.38), align="right")

    streams: list[bytes] = []
    row_cursor = 0
    for page_index in range(page_count):
        commands: list[str] = []
        page_number = page_index + 1
        draw_header(commands, page_number)
        if page_index == 0:
            draw_summary(commands)
            draw_charts(commands)
            pdf_text(commands, margin, 278, "RINCIAN DATA KEUANGAN", 8, bold=True, color=(0.09, 0.25, 0.31))
            table_top = first_table_top
            capacity = first_page_rows
        else:
            pdf_text(commands, margin, 504, "RINCIAN DATA KEUANGAN - LANJUTAN", 8, bold=True, color=(0.09, 0.25, 0.31))
            table_top = continuation_table_top
            capacity = continuation_page_rows
        chunk = rows[row_cursor:row_cursor + capacity]
        draw_table(commands, chunk, table_top, row_cursor)
        row_cursor += len(chunk)
        if not rows and page_index == 0:
            pdf_text(commands, margin + 8, first_table_top - 42, "Tidak ada data pada cakupan laporan ini.", 7, color=(0.38, 0.47, 0.49))
        draw_footer(commands, page_number)
        streams.append("\n".join(commands).encode("latin-1", "replace"))

    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R /Info 5 0 R >>",
        b"<< /Type /Pages /Kids [" + b" ".join(f"{6 + 2 * index} 0 R".encode() for index in range(page_count)) + b"] /Count " + str(page_count).encode() + b" >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
        b"<< /Title (" + safe_text("PANGANKU - " + title).encode("latin-1", "replace") + b") /Author (PANGANKU) >>",
    ]
    for index, stream in enumerate(streams):
        page_id = 6 + index * 2
        content_id = page_id + 1
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_width:.0f} {page_height:.0f}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>".encode()
        )
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")

    output = BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(output.tell())
        output.write(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref_offset = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode())
    output.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 5 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode()
    )
    return output.getvalue()
