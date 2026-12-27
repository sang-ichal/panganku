"""Dependency-free XLSX and PDF report exports with a summary chart."""
from io import BytesIO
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


def build_pdf(headers: list[str], rows: list[list[Any]], title: str, chart_value_column: int) -> bytes:
    """Create a compact multipage PDF with a vector bar chart and tabular rows."""
    page_rows = 20
    chunks = [rows[index:index + page_rows] for index in range(0, len(rows), page_rows)] or [[]]

    def text(value: Any) -> str:
        safe = str(value if value is not None else "").encode("latin-1", "replace").decode("latin-1")
        return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    streams: list[bytes] = []
    for page_index, chunk in enumerate(chunks):
        commands = ["0.08 0.22 0.16 rg", "24 552 794 28 re f", "BT /F1 16 Tf 35 561 Td (PANGANKU - " + text(title) + ") Tj ET"]
        start_y = 530
        if page_index == 0 and rows:
            chart_top, chart_bottom = 510, 435
            commands.extend(["0.94 0.97 0.91 rg", f"24 {chart_bottom} 794 {chart_top-chart_bottom} re f"])
            values = [float(row[chart_value_column] or 0) for row in rows[:8] if chart_value_column < len(row)]
            max_value = max((abs(value) for value in values), default=1) or 1
            for index, row in enumerate(rows[:8]):
                value = float(row[chart_value_column] or 0) if chart_value_column < len(row) else 0
                y = chart_top - 16 - index * 8
                bar_width = 320 * abs(value) / max_value
                commands.extend([
                    "BT /F1 7 Tf 32 " + str(y) + " Td (" + text(str(row[0])[:28]) + ") Tj ET",
                    "0.75 0.95 0.39 rg",
                    f"235 {y-1} {bar_width:.1f} 5 re f",
                    "BT /F1 7 Tf " + str(min(570, 240 + bar_width)) + f" {y} Td ({text(value)}) Tj ET",
                ])
            commands.append("BT /F1 8 Tf 32 440 Td (" + text("Grafik: " + headers[chart_value_column]) + ") Tj ET")
            start_y = 420
        width = 794 / max(1, len(headers))
        commands.extend(["0.75 0.95 0.39 rg", f"24 {start_y-15} 794 17 re f"])
        for col, header in enumerate(headers):
            commands.append(f"BT /F1 6 Tf {27+col*width:.1f} {start_y-10} Td ({text(header[:18])}) Tj ET")
        for row_index, row in enumerate(chunk):
            y = start_y - 32 - row_index * 17
            if y < 22:
                break
            if row_index % 2 == 0:
                commands.extend(["0.96 0.97 0.95 rg", f"24 {y-5} 794 15 re f"])
            for col, value in enumerate(row[:len(headers)]):
                commands.append(f"BT /F1 6 Tf {27+col*width:.1f} {y} Td ({text(str(value)[:18])}) Tj ET")
        commands.append(f"BT /F1 7 Tf 730 12 Td ({page_index+1}/{len(chunks)}) Tj ET")
        streams.append("\n".join(commands).encode("latin-1", "replace"))

    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [" + b" ".join(f"{4 + 2*i} 0 R".encode() for i in range(len(streams))) + b"] /Count " + str(len(streams)).encode() + b" >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for index, stream in enumerate(streams):
        page_id = 4 + index * 2
        content_id = page_id + 1
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 595] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>".encode()
        )
        objects.append(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        )

    output = BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(output.tell())
        output.write(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref_offset = output.tell()
    output.write(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode())
    output.write(
        f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode()
    )
    return output.getvalue()
