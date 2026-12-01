"""Generate the simplified, cleanly formatted BCET Project Synopsis (.docx) for PulseStream.

Includes embedded high-resolution DFD, UML Sequence, UML Class, System Architecture,
Methodology Flowchart, and 3-member Project Schedule diagrams, with accurate codebase details.
"""

import argparse
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


def set_cell_background(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=90, bottom=90, left=130, right=130) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def add_page_number_footer(section) -> None:
    """Add centered page number field to footer."""
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_pre = p.add_run("Page ")
    run_pre.font.name = "Times New Roman"
    run_pre.font.size = Pt(10)
    run_pre.font.color.rgb = RGBColor(90, 90, 90)

    fldSimple = OxmlElement("w:fldSimple")
    fldSimple.set(qn("w:instr"), "PAGE")
    p._p.append(fldSimple)


def create_synopsis_document(diagrams_dir: Path, out_path: Path) -> None:
    doc = Document()

    # Page Setup: A4, Left 1.5 in, others 1.0 in (BCET official format)
    for section in doc.sections:
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
        section.left_margin = Inches(1.5)
        section.right_margin = Inches(1.0)
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        add_page_number_footer(section)

    normal_style = doc.styles["Normal"]
    normal_font = normal_style.font
    normal_font.name = "Times New Roman"
    normal_font.size = Pt(12)
    normal_font.color.rgb = RGBColor(0, 0, 0)
    normal_style.paragraph_format.line_spacing = 1.5
    normal_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal_style.paragraph_format.space_after = Pt(6)

    def add_title(text, size=16, space_after=10, align=WD_ALIGN_PARAGRAPH.CENTER):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.3
        run = p.add_run(text)
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        return p

    def add_heading_1(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.3
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(16)
        return p

    def add_heading_2(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.3
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(14)
        return p

    def add_p(text, bold_prefix=None, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_after = Pt(6)
        if bold_prefix:
            r_pre = p.add_run(bold_prefix)
            r_pre.bold = True
            r_pre.font.name = "Times New Roman"
            r_pre.font.size = Pt(12)
        r = p.add_run(text)
        r.italic = italic
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
        return p

    def add_code_block(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Inches(0.3)
        p.paragraph_format.line_spacing = 1.25
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(8)
        r = p.add_run(text)
        r.font.name = "Consolas"
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor(20, 30, 50)
        return p

    def add_bullet(text, bold_prefix=None):
        p = doc.add_paragraph(style="List Bullet")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_after = Pt(4)
        if bold_prefix:
            r_pre = p.add_run(bold_prefix)
            r_pre.bold = True
            r_pre.font.name = "Times New Roman"
            r_pre.font.size = Pt(12)
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
        return p

    def add_figure(filename: str, caption: str, width_in: float = 5.65):
        img_path = diagrams_dir / filename
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(3)
        p_img.paragraph_format.keep_with_next = True
        if img_path.exists():
            run = p_img.add_run()
            run.add_picture(str(img_path), width=Inches(width_in))
        else:
            p_img.add_run(f"[Missing diagram: {filename}]")

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(8)
        rc = p_cap.add_run(caption)
        rc.italic = True
        rc.bold = True
        rc.font.name = "Times New Roman"
        rc.font.size = Pt(10.5)

    def add_table_caption(caption: str):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(caption)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)

    def style_table(table, col_widths, headers, data, center_first_col=True):
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = "Table Grid"
        hdr_cells = table.rows[0].cells
        for i, header_text in enumerate(headers):
            hdr_cells[i].text = header_text
            set_cell_background(hdr_cells[i], "1E293B")
            set_cell_margins(hdr_cells[i], top=100, bottom=100, left=120, right=120)
            p = hdr_cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            p.runs[0].font.name = "Times New Roman"
            p.runs[0].font.size = Pt(10)
            p.runs[0].font.bold = True
            p.runs[0].font.color.rgb = RGBColor(255, 255, 255)

        for row_idx, row_data in enumerate(data):
            row_cells = table.add_row().cells
            bg_color = "F8FAFC" if row_idx % 2 == 1 else "FFFFFF"
            for col_idx, cell_value in enumerate(row_data):
                row_cells[col_idx].text = str(cell_value)
                set_cell_background(row_cells[col_idx], bg_color)
                set_cell_margins(row_cells[col_idx], top=85, bottom=85, left=120, right=120)
                p = row_cells[col_idx].paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.2
                if col_idx == 0 and center_first_col:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                if p.runs:
                    p.runs[0].font.name = "Times New Roman"
                    p.runs[0].font.size = Pt(10)

        for row in table.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)

    # ==============================================================================
    # 1. COVER PAGE
    # ==============================================================================
    add_title("BENGAL COLLEGE OF ENGINEERING & TECHNOLOGY", size=18, space_after=4)
    add_title("DURGAPUR, WEST BENGAL", size=14, space_after=22)
    add_title("FINAL YEAR PROJECT SYNOPSIS", size=16, space_after=6)
    add_title("ON", size=12, space_after=6)
    add_title("PULSESTREAM: REAL-TIME E-COMMERCE STREAM ANALYTICS", size=15, space_after=24)

    add_p("Submitted in partial fulfilment of the requirements for the award of the degree of", align=WD_ALIGN_PARAGRAPH.CENTER)
    add_title("BACHELOR OF TECHNOLOGY", size=13, space_after=2)
    add_p("IN", align=WD_ALIGN_PARAGRAPH.CENTER)
    add_title("COMPUTER SCIENCE & ENGINEERING", size=13, space_after=20)

    add_title("Submitted by", size=12, space_after=6)
    student_table = doc.add_table(rows=1, cols=2)
    style_table(
        student_table,
        [3.1, 2.4],
        ["Student Name", "University Roll Number"],
        [
            ["Tanay Sinha", "12500123179"],
            ["Riyan Akbar", "12500123130"],
            ["Vaibhav Anand", "12500123181"],
        ],
        center_first_col=False,
    )

    p_guide = doc.add_paragraph()
    p_guide.paragraph_format.space_before = Pt(28)
    p_guide.paragraph_format.space_after = Pt(2)
    p_guide.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_g1 = p_guide.add_run("Under the guidance of\n")
    r_g1.font.name = "Times New Roman"
    r_g1.font.size = Pt(11)
    r_g2 = p_guide.add_run("Bidisha Roy\n")
    r_g2.font.name = "Times New Roman"
    r_g2.font.size = Pt(12)
    r_g2.bold = True
    r_g3 = p_guide.add_run("Department of Computer Science & Engineering\nAcademic Session: 2026–2027 | Semester VII")
    r_g3.font.name = "Times New Roman"
    r_g3.font.size = Pt(11)

    doc.add_page_break()

    # ==============================================================================
    # 2. CERTIFICATE OF APPROVAL
    # ==============================================================================
    add_heading_1("Certificate of Approval")
    add_p(
        "This is to certify that the project synopsis entitled “PULSESTREAM: REAL-TIME E-COMMERCE STREAM ANALYTICS”, "
        "submitted by the students of the 7th Semester, Department of Computer Science & Engineering, Bengal College of "
        "Engineering & Technology, Durgapur, has been prepared under the guidance of the assigned project supervisor."
    )
    add_p(
        "The proposed work has been examined and is approved for further development as part of the final year B.Tech "
        "project for the academic session 2026–2027. The students shall carry out the proposed work in accordance with "
        "the academic requirements of the Department and the University."
    )

    p_sig1 = doc.add_paragraph()
    p_sig1.paragraph_format.space_before = Pt(65)
    p_sig1.paragraph_format.space_after = Pt(50)
    p_sig1.paragraph_format.line_spacing = 1.3
    p_sig1.add_run("_______________________________\t\t_______________________________\n")
    p_sig1.add_run("Signature of Project Supervisor\t\tSignature of Project Coordinator / Convener").bold = True

    p_sig2 = doc.add_paragraph()
    p_sig2.paragraph_format.space_before = Pt(45)
    p_sig2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sig2.add_run("_________________________________________\n")
    p_sig2.add_run("Signature and Seal of HOD, CSE\n").bold = True
    p_sig2.add_run("Department of Computer Science & Engineering\nBengal College of Engineering & Technology, Durgapur")

    doc.add_page_break()

    # ==============================================================================
    # 3. DECLARATION & ACKNOWLEDGEMENT
    # ==============================================================================
    add_heading_1("Declaration")
    add_p(
        "We hereby declare that the project synopsis entitled “PULSESTREAM: REAL-TIME E-COMMERCE STREAM ANALYTICS” "
        "is an original proposal prepared by us under the guidance of our assigned project supervisor. All research "
        "papers, books, datasets, and software libraries consulted have been duly acknowledged and cited."
    )
    add_p(
        "We further declare that this work has not been submitted elsewhere for the award of any degree or diploma. "
        "We are responsible for the authenticity of the design, source code, tests, and technical details presented."
    )

    dec_table = doc.add_table(rows=1, cols=3)
    style_table(
        dec_table,
        [2.4, 1.9, 1.4],
        ["Student Name", "University Roll Number", "Signature"],
        [
            ["Tanay Sinha", "12500123179", ""],
            ["Riyan Akbar", "12500123130", ""],
            ["Vaibhav Anand", "12500123181", ""],
        ],
        center_first_col=False,
    )

    p_dec_foot = doc.add_paragraph()
    p_dec_foot.paragraph_format.space_before = Pt(18)
    p_dec_foot.add_run("Date: ___________________\nPlace: Durgapur, West Bengal")

    doc.add_paragraph().paragraph_format.space_before = Pt(18)
    add_heading_1("Acknowledgement")
    add_p(
        "We express our sincere gratitude to our Project Supervisor, Bidisha Roy, Department of Computer Science & "
        "Engineering, Bengal College of Engineering & Technology, Durgapur, for her technical guidance, feedback, and "
        "consistent encouragement throughout the preparation of this project synopsis."
    )
    add_p(
        "We also thank the Head of the Department (CSE) and the Project Coordinators for providing laboratory support "
        "and a supportive academic environment, as well as our peers for helpful discussions during system design."
    )

    doc.add_page_break()

    # ==============================================================================
    # 4. ABSTRACT AND KEYWORDS
    # ==============================================================================
    add_heading_1("Abstract and Keywords")
    add_p(
        "Online shopping websites generate live activity every second as customers view products, add items to carts, "
        "and place orders. Traditional reporting systems store these actions in a database and update charts only after "
        "scheduled batch jobs or repeated database queries. That delay makes it hard for small and medium businesses "
        "to spot sudden order spikes, checkout issues, or trending products right away. On the other hand, big-data "
        "streaming stacks like Apache Kafka and Apache Flink require heavy servers, Docker setups, and complex maintenance."
    )
    add_p(
        "PulseStream solves this middle-ground problem by providing a lightweight, pure-Python real-time analytics engine "
        "with zero external software dependencies. Incoming JSON events are sent to an asynchronous FastAPI endpoint "
        "(POST /api/v1/events), checked using strict Pydantic rules, and placed into an in-memory asyncio.Queue buffer. "
        "A background worker reads events from the queue and updates a 60-second sliding window built with Python's "
        "collections.deque. It calculates live Events Per Second (EPS), total and 60-second rolling revenue in INR (₹), "
        "Purchase-to-View Ratio, category counts, and device breakdowns in O(1) incremental time."
    )
    add_p(
        "Results are sent to the browser dashboard over a persistent WebSocket (/ws/analytics) using a two-speed update "
        "model: a regular 1-second metrics refresh for charts and an immediate push whenever a purchase happens. The "
        "current Semester VII prototype includes a synthetic Indian e-commerce event generator (12 Indian cities, 24 "
        "products), automated unit and integration tests (tests/test_pipeline.py), and a live Chart.js dashboard, with "
        "a clean upgrade path to Redis Pub/Sub or Apache Kafka in future phases."
    )
    add_p(
        "Real-Time Analytics, Sliding Window, FastAPI, asyncio.Queue, WebSockets, E-Commerce Telemetry, Pure Python.",
        bold_prefix="Keywords: ",
    )

    doc.add_page_break()

    # ==============================================================================
    # 5. TABLE OF CONTENTS, LIST OF FIGURES, LIST OF TABLES
    # ==============================================================================
    add_heading_1("Table of Contents")
    toc_table = doc.add_table(rows=1, cols=2)
    style_table(
        toc_table,
        [4.8, 0.9],
        ["Section", "Page"],
        [
            ["Cover Page", "1"],
            ["Certificate of Approval", "2"],
            ["Declaration & Acknowledgement", "3"],
            ["Abstract and Keywords", "4"],
            ["Table of Contents, Figures, Tables & Abbreviations", "5"],
            ["Chapter 1: Introduction", "6"],
            ["Chapter 2: Literature Survey", "9"],
            ["Chapter 3: Problem Definition and Objectives", "12"],
            ["Chapter 4: Proposed Methodology", "14"],
            ["Chapter 5: System Design and Architecture", "18"],
            ["Chapter 6: System Requirements", "24"],
            ["Chapter 7: Implementation and Work Plan", "26"],
            ["Chapter 8: Expected Results and Performance Evaluation", "29"],
            ["Chapter 9: Conclusion and Future Scope", "31"],
            ["References", "32"],
        ],
        center_first_col=False,
    )

    doc.add_paragraph().paragraph_format.space_before = Pt(10)
    add_heading_2("List of Figures")
    lof_table = doc.add_table(rows=1, cols=2)
    style_table(
        lof_table,
        [4.8, 0.9],
        ["Figure Title", "Page"],
        [
            ["Fig. 1. PulseStream Incremental Project Methodology Flowchart", "14"],
            ["Fig. 2. Proposed End-to-End PulseStream System Architecture", "18"],
            ["Fig. 3. Data Flow Diagram (Level 0 Context & Level 1 Detailed DFD)", "20"],
            ["Fig. 4. UML Sequence Diagram for Ingestion, Processing & Broadcast", "21"],
            ["Fig. 5. UML Class Diagram for Core Data Models and Services", "22"],
            ["Fig. 6. Six-Month Project Schedule (3-Member Team)", "27"],
        ],
        center_first_col=False,
    )

    doc.add_paragraph().paragraph_format.space_before = Pt(10)
    add_heading_2("List of Tables")
    lot_table = doc.add_table(rows=1, cols=2)
    style_table(
        lot_table,
        [4.8, 0.9],
        ["Table Title", "Page"],
        [
            ["TABLE I. Summary of Literature Survey and Existing Systems", "10"],
            ["TABLE II. Hardware and Software Specifications", "24"],
            ["TABLE III. Work Breakdown and 3-Member Team Allocation", "27"],
            ["TABLE IV. Verification Matrix and Evaluation Criteria", "29"],
            ["TABLE V. Comparison Between Traditional Polling, Clusters, and PulseStream", "30"],
        ],
        center_first_col=False,
    )

    doc.add_paragraph().paragraph_format.space_before = Pt(10)
    add_heading_2("List of Abbreviations")
    abbr_table = doc.add_table(rows=1, cols=2)
    style_table(
        abbr_table,
        [1.5, 4.2],
        ["Abbreviation", "Full Form"],
        [
            ["API / REST", "Application Programming Interface / Representational State Transfer"],
            ["ASGI", "Asynchronous Server Gateway Interface"],
            ["DFD / UML", "Data Flow Diagram / Unified Modeling Language"],
            ["DOM / XSS", "Document Object Model / Cross-Site Scripting"],
            ["EPS / GMV", "Events Per Second / Gross Merchandise Value (Total Sales Value)"],
            ["INR (₹)", "Indian Rupee"],
            ["JSON / HTTP", "JavaScript Object Notation / Hypertext Transfer Protocol"],
            ["RDBMS", "Relational Database Management System (e.g., MySQL, PostgreSQL)"],
            ["WS", "WebSocket Protocol (ws://)"],
        ],
        center_first_col=False,
    )

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 1: INTRODUCTION
    # ==============================================================================
    add_heading_1("Chapter 1: Introduction")

    add_heading_2("1.1 Background of the Project")
    add_p(
        "Every time a shopper opens an e-commerce website, actions like viewing a product, adding an item to the cart, "
        "and completing a payment create small data records called events. During busy hours or festival sales, even a "
        "growing online store can produce dozens or hundreds of events every second."
    )
    add_p(
        "Older analytics setups save these logs to disk and run summary jobs every hour or once a day. While daily "
        "reports are useful for accounting, they are too slow for live operations. If a store wants to notice a sudden "
        "spike in demand, track live sales during a flash sale, or see which product categories are moving right now, "
        "it needs an analytics system that updates within a second."
    )

    add_heading_2("1.2 Motivation")
    add_p(
        "Today, developers and small-to-medium businesses face a gap between two extremes. On one side are enterprise "
        "streaming tools like Apache Kafka, Apache Flink, and Spark Streaming. They handle huge scale, but they need "
        "heavy RAM, Java Virtual Machines (JVM), Docker containers, and dedicated setup effort. For a college prototype "
        "or a smaller retailer, running a multi-container cluster is overly complex and expensive."
    )
    add_p(
        "On the other side is simple database polling, where a dashboard repeatedly queries a SQL database every 10 to "
        "30 seconds. This project is motivated by the need for a clean 'missing middle' solution: a fast, real-time "
        "streaming pipeline written in standard Python that runs directly on a normal computer without Docker, Redis, "
        "or external database servers."
    )

    add_heading_2("1.3 Present Scenario")
    add_p(
        "Many mid-sized web apps show 'live' metrics by storing every click in a relational database (such as MySQL or "
        "PostgreSQL) and running timer-based HTTP GET queries from the browser. Running COUNT and SUM queries over "
        "recent timestamps slows down the same database that handles customer orders, wastes CPU when traffic is idle, "
        "and leaves numbers outdated between polling intervals. Managed cloud streaming services solve the setup effort "
        "but add ongoing monthly costs and vendor lock-in."
    )

    add_heading_2("1.4 Need for the Proposed System")
    add_p("To avoid both heavy server clusters and slow database polling, we need a lightweight system that:")
    add_bullet("Accepts incoming event JSON over a fast, non-blocking REST API with strict input checks.")
    add_bullet("Separates event reception from metric calculation using an in-memory asyncio.Queue buffer.")
    add_bullet("Tracks the last 60 seconds of activity directly in RAM using a double-ended queue (collections.deque).")
    add_bullet("Pushes updates to connected browser dashboards over WebSockets instead of repeated browser polling.")
    add_bullet("Runs natively on Windows, macOS, or Linux using only Python packages, while staying modular for future scaling.")

    add_heading_2("1.5 Scope of the Project")
    add_p("The Semester VII scope of PulseStream covers the following working components:")
    add_bullet("A synthetic event generator simulating 200 users, 24 products across 5 categories, INR (₹) pricing, and 12 Indian cities.")
    add_bullet("A FastAPI backend that validates incoming payloads with Pydantic and queues them asynchronously.")
    add_bullet("An in-memory 60-second sliding-window engine that computes EPS, lifetime/rolling revenue, category share, device split, and Purchase-to-View Ratio.")
    add_bullet("A WebSocket server that sends 1-second periodic snapshots plus instant notifications for purchase events.")
    add_bullet("A dark-mode Chart.js web dashboard with an XSS-safe live purchase ticker and an automated unittest suite (tests/test_pipeline.py).")

    add_heading_2("1.6 Organization of the Synopsis")
    add_p(
        "Chapter 2 reviews existing research and streaming tools. Chapter 3 states the problem and objectives. "
        "Chapter 4 explains the methodology, validation rules, and sliding-window math. Chapter 5 presents the system "
        "architecture, DFD, and UML diagrams. Chapter 6 covers hardware and software needs. Chapter 7 gives the 3-member "
        "work plan. Chapter 8 describes verification tests and comparisons, and Chapter 9 concludes with future scope."
    )

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 2: LITERATURE SURVEY
    # ==============================================================================
    add_heading_1("Chapter 2: Literature Survey")

    add_heading_2("2.1 Introduction")
    add_p(
        "Over the last two decades, data processing has shifted from static database queries toward continuous stream "
        "processing. This chapter reviews foundational stream-processing papers, popular open-source tools, and the "
        "web transport technologies used in PulseStream."
    )

    add_heading_2("2.2 Review of Existing Research")
    add_p(
        "Babcock et al. [1] defined the core ideas of Data Stream Management Systems (DSMS). They showed that live "
        "streams are continuous and unbounded, so systems must process items in a single pass inside limited memory "
        "rather than storing everything first like a traditional database."
    )
    add_p(
        "Stonebraker et al. [2] outlined eight practical rules for real-time stream processing, including keeping data "
        "in motion without waiting for disk writes, supporting sliding time windows, and keeping latency low."
    )
    add_p(
        "Kreps et al. [3] introduced Apache Kafka as a distributed commit log that separates event producers from "
        "analytics consumers. While Kafka is an industry standard for huge workloads, running it requires broker "
        "coordination and large memory overhead, which is heavy for small deployments."
    )
    add_p(
        "Carbone et al. [4] presented Apache Flink for low-latency stateful streaming with sliding windows, and Zaharia "
        "et al. [5] introduced Spark Streaming using small time-based micro-batches. Micro-batching simplifies fault "
        "recovery, but grouping events into batches introduces an unavoidable delay."
    )
    add_p(
        "Gedik [6] studied sliding-window state management and pruning techniques, showing how time-ordered queues allow "
        "old events to expire cleanly without scanning the entire history each time."
    )
    add_p(
        "Fette and Melnikov [7] standardized the WebSocket protocol (RFC 6455), enabling a single open connection "
        "between server and browser so updates can be pushed instantly without repeating HTTP headers. Ramirez [8] "
        "created FastAPI on Python's ASGI async event loop, combining high concurrency with automatic Pydantic validation."
    )

    add_heading_2("2.3 Existing Methods and Technologies")
    add_bullet("Heavy Distributed Clusters (Kafka + Flink/Spark): Built for massive scale, but require Docker/JVM infrastructure and DevOps expertise.")
    add_bullet("In-Memory Cache Brokers (Redis Pub/Sub): Fast message routing, though window calculations still need separate worker code and a running Redis server.")
    add_bullet("Database Polling (MySQL/PostgreSQL): Easy to write initially, but repeated timer queries cause table contention and stale metrics.")

    add_heading_2("2.4 Comparative Analysis")
    add_table_caption("TABLE I: Summary of Literature Survey and Existing Systems")
    t1 = doc.add_table(rows=1, cols=5)
    style_table(
        t1,
        [0.5, 1.35, 1.25, 1.55, 1.45],
        ["Ref.", "Author / Year", "Focus", "Key Contribution", "Limitation for Small Setups"],
        [
            ["[1]", "Babcock et al. (2002)", "DSMS theory", "Single-pass processing in bounded memory.", "Conceptual model; no modern web API layer."],
            ["[2]", "Stonebraker et al. (2005)", "8 streaming rules", "Process data in-flight without disk bottlenecks.", "Design guidelines without a lightweight starter code."],
            ["[3]", "Kreps et al. (2011)", "Apache Kafka", "Decoupled producer-consumer event log.", "Heavy setup and JVM memory footprint."],
            ["[4]", "Carbone et al. (2015)", "Apache Flink", "Stateful event-time window operators.", "Complex cluster setup for moderate traffic."],
            ["[5]", "Zaharia et al. (2013)", "Spark Streaming", "Fault-tolerant micro-batch streaming.", "Batch interval creates unavoidable delay."],
            ["[6]", "Gedik (2015)", "Sliding windows", "Efficient window state eviction and parallelism.", "Focused on cluster operators, not live UIs."],
            ["[7]", "Fette et al. (2011)", "WebSocket (RFC 6455)", "Two-way persistent browser connection.", "Transport protocol only; needs backend state logic."],
            ["[8]", "Ramirez (2020)", "FastAPI", "Fast async REST APIs + Pydantic validation.", "Needs custom queue & window code for streaming."],
        ],
    )

    add_heading_2("2.5 Limitations of Existing Systems")
    add_bullet("Complex Infrastructure: Enterprise streaming stacks require containers, external brokers, and high RAM.")
    add_bullet("Polling & Batch Delays: Periodic SQL queries and micro-batches delay visibility by seconds or minutes.")
    add_bullet("Database Load: Running live analytics on the main order database risks slowing down customer checkouts.")

    add_heading_2("2.6 Research Gap")
    add_p(
        "Most existing work focuses either on multi-node enterprise clusters or basic database dashboards. There is a "
        "clear gap for a compact, single-process Python design that combines async event queuing, O(1) in-memory sliding "
        "windows, and dual-cadence WebSocket updates with zero third-party server installations."
    )

    add_heading_2("2.7 Summary")
    add_p(
        "The survey confirms that real-time analytics depends on non-blocking ingestion, memory-based sliding windows, "
        "and push delivery. PulseStream applies these proven ideas in a simple, pure-Python architecture."
    )

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 3: PROBLEM DEFINITION AND OBJECTIVES
    # ==============================================================================
    add_heading_1("Chapter 3: Problem Definition and Objectives")

    add_heading_2("3.1 Problem Statement")
    add_p(
        "Small and medium e-commerce platforms struggle to display live store activity without hurting checkout speed "
        "or paying for complex server clusters. Querying a relational database every few seconds causes lag and lock "
        "contention, while setting up Apache Kafka or Flink demands heavy memory and operational overhead."
    )
    add_p(
        "The core problem addressed by this project is: How can we design a pure-Python streaming pipeline that validates "
        "incoming clickstream events, computes rolling 60-second business metrics in RAM, and pushes live updates to a "
        "web dashboard over WebSockets without requiring external databases or message brokers?"
    )

    add_heading_2("3.2 Research Gap")
    add_p(
        "There is a lack of simple, ready-to-run Python reference architectures that demonstrate real streaming concepts—"
        "decoupled queues, bounded sliding windows, and instant WebSocket pushes—using standard async tools instead of "
        "heavy external services."
    )

    add_heading_2("3.3 Aim of the Project")
    add_p(
        "The aim of PulseStream is to design, implement, and test a lightweight real-time e-commerce analytics engine "
        "and live browser dashboard using FastAPI, asyncio.Queue, collections.deque, and WebSockets."
    )

    add_heading_2("3.4 Specific Objectives")
    add_bullet("Validated Ingestion API: Build POST /api/v1/events with Pydantic checks (string length limits, price/quantity bounds, ISO-8601 timestamps) returning HTTP 202 on success or HTTP 422 on bad input.")
    add_bullet("In-Memory Event Buffer: Use asyncio.Queue (default max size 20,000) with proper task completion tracking (task_done()) to decouple ingestion from processing.")
    add_bullet("O(1) Sliding-Window Aggregator: Use collections.deque with Python's monotonic clock to track a rolling 60-second window, updating rolling revenue incrementally on arrival and expiry.")
    add_bullet("WebSocket Push Manager: Broadcast a periodic snapshot every 1 second plus instant purchase alerts, enforcing connection limits, 2-second send timeouts, and automatic cleanup of broken clients.")
    add_bullet("Interactive Dashboard (INR): Display live KPIs in ₹, Chart.js velocity and category charts, device share, and an XSS-safe live purchase ticker.")
    add_bullet("Verification Suite: Build automated unit and integration tests in tests/test_pipeline.py covering validation, queue behavior, window expiry, and WebSocket broadcasts.")

    add_heading_2("3.5 Scope and Constraints")
    add_p(
        "Scope: Real-time processing of simulated view, add-to-cart, and purchase events; 60-second rolling KPIs; live "
        "WebSocket and REST snapshot delivery."
    )
    add_p(
        "Constraints: Because all state is kept in RAM (Option C prototype), restarting the backend server resets active "
        "counters and window history, and throughput is bounded by a single Python process."
    )

    add_heading_2("3.6 Proposed Contribution")
    add_bullet("A zero-Docker, zero-database streaming analytics prototype that runs locally in two terminal commands.")
    add_bullet("An incremental O(1) sliding-window revenue and startup-aware EPS calculation without re-scanning the window.")
    add_bullet("A modular codebase structure ready to upgrade from asyncio.Queue (Option C) to Redis Pub/Sub (Option B) or Kafka (Option A).")

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 4: PROPOSED METHODOLOGY
    # ==============================================================================
    add_heading_1("Chapter 4: Proposed Methodology")

    add_heading_2("4.1 Overview")
    add_p(
        "PulseStream is built step by step using an incremental engineering workflow: first analyzing the small-business "
        "streaming gap, then building the data schema and async queue, implementing the 60-second window engine, adding "
        "the WebSocket dashboard, and verifying everything with automated and live tests. Fig. 1 shows this workflow."
    )
    add_figure("fig1_methodology.png", "Fig. 1. PulseStream Incremental Project Methodology Flowchart.", width_in=5.6)

    add_heading_2("4.2 Input Data and Event Schema")
    add_p(
        "The synthetic generator (data_generator/generator.py) creates a pool of 200 user IDs using Faker and picks "
        "random products from 24 items across 5 categories (Electronics, Fashion, Home & Living, Books & Media, and "
        "Beauty & Health) defined in data_generator/config.py. Prices are in INR (₹), and locations are chosen from "
        "12 Indian cities (Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai, Kolkata, Ahmedabad, Jaipur, Chandigarh, "
        "Surat, and Lucknow). Each JSON event E follows this structure:"
    )
    add_code_block(
        "E = {\n"
        '  "event_id": UUIDv4, "timestamp": ISO-8601 UTC,\n'
        '  "event_type": "view (70%) | add_to_cart (20%) | purchase (10%)",\n'
        '  "user_id": "usr_XXXXX", "product_id": "prod_1XX", "product_name": str,\n'
        '  "category": str, "price": float (INR), "quantity": int,\n'
        '  "device": "desktop (45%) | mobile (45%) | tablet (10%)",\n'
        '  "location": {"city": Indian City, "country": "India"}\n'
        "}"
    )

    add_heading_2("4.3 Input Validation")
    add_p(
        "Every incoming HTTP POST request to /api/v1/events is validated by Pydantic (EventPayload in "
        "backend/app/models/event.py). Validation enforces string length limits (e.g., product_name up to 150 chars, "
        "IDs up to 64 chars, city/country up to 100 chars), price between 0 and 10,000,000, quantity between 1 and 1,000, "
        "allowed event_type and device literals, and a valid ISO-8601 timestamp. Invalid requests are rejected immediately "
        "with HTTP 422 Unprocessable Entity."
    )

    add_heading_2("4.4 Core Processing Pipeline")
    add_bullet("Step 1 (Ingestion Endpoint): POST /api/v1/events puts the validated event into asyncio.Queue via push_event() and returns HTTP 202 Accepted right away.")
    add_bullet("Step 2 (Consumer Worker): event_queue_consumer_worker() pulls events with get_next_event(), updates the aggregator, and always calls mark_event_done() inside a finally block.")
    add_bullet("Step 3 (Dual-Cadence Broadcast): Purchase events trigger an immediate WebSocket push ('instant_purchase'), while metrics_broadcaster_worker() sends a 'periodic_refresh' snapshot every 1.0 second.")

    add_heading_2("4.5 Sliding-Window Algorithm")
    add_p("Algorithm 1 shows how LiveAnalyticsAggregator updates metrics and removes expired events in O(1) amortized time:")
    add_code_block(
        "Algorithm 1: Sliding-Window Aggregation & Incremental Revenue Update\n"
        "1. Read current monotonic time: now_mono = time.monotonic()\n"
        "2. Increment total_events_lifetime, device_counts[E.device], category_counts[E.category]\n"
        "3. Append (now_mono, E) to the right end of _sliding_window (collections.deque)\n"
        "4. If E.event_type == 'purchase':\n"
        "     amount = round(E.price * E.quantity, 2)\n"
        "     Add amount to total_revenue_lifetime, rolling_revenue, and category_revenue[E.category]\n"
        "     Prepend TickerItem to recent_purchases (deque with maxlen=20)\n"
        "5. Evict old events: cutoff = now_mono - window_seconds (60s)\n"
        "   While _sliding_window is non-empty and _sliding_window[0].time < cutoff:\n"
        "     expired = _sliding_window.popleft()\n"
        "     If expired is a purchase: rolling_revenue = max(0.0, rolling_revenue - expired_amount)\n"
        "6. Build and return MetricsSnapshot plus is_purchase flag"
    )

    add_heading_2("4.6 Mathematical Formulas")
    add_p("Let W(t) be the set of events currently inside the 60-second window at monotonic time t:")
    add_bullet("Startup-Aware Events Per Second: effective_window = min(60.0, max(t - started_at, 1.0)); EPS(t) = |W(t)| / effective_window. Using elapsed time during the first 60 seconds avoids artificially low startup EPS readings.")
    add_bullet("Rolling 60-Second Revenue (GMV): Maintained incrementally by adding (price * quantity) on purchase arrival and subtracting it when the purchase exits W(t), avoiding an O(N) loop over the deque.")
    add_bullet("Purchase-to-View Ratio: Ratio = (purchases_count / max(1, views_count)) * 100% (shown as 0.0% when views_count is 0).")
    add_bullet("Time Complexity: Because monotonic timestamps only move forward, each event is appended once and popped at most once, giving O(1) amortized time per event.")

    add_heading_2("4.7 Testing and Validation Strategy")
    add_p("Verification uses two honest, reproducible layers already implemented in the repository:")
    add_bullet("Automated Unit & Integration Suite (tests/test_pipeline.py): Uses Python's unittest and httpx.ASGITransport to verify 50-event aggregation, view/purchase math, 60-second expiry via mocked time.monotonic, CLI positive_rate validation, queue backpressure and task_done(), HTTP 202/422 API validation, ConnectionManager max-connection cap and stale-client pruning, and consumer worker broadcast behavior with an XSS payload.")
    add_bullet("Live Local Streaming Verification: Running Uvicorn and data_generator/generator.py (e.g., --rate 5 or --rate 10) while watching the browser dashboard confirm live KPI updates, INR formatting, and instant purchase cards.")

    add_heading_2("4.8 Methodological Limitations")
    add_p(
        "All active metrics live in RAM, so stopping the backend server clears the current session's counts and rolling "
        "window. Also, processing runs in a single Python process without horizontal clustering."
    )

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 5: SYSTEM DESIGN AND ARCHITECTURE
    # ==============================================================================
    add_heading_1("Chapter 5: System Design and Architecture")

    add_heading_2("5.1 Proposed System Architecture")
    add_p(
        "PulseStream follows a clean four-stage pipeline: (1) Event Source, (2) FastAPI Ingestion & In-Memory Queue, "
        "(3) Stream Analytics Engine & WebSocket Manager, and (4) Live Browser Dashboard. Fig. 2 illustrates the complete "
        "architecture and how components communicate."
    )
    add_figure("fig2_architecture.png", "Fig. 2. Proposed End-to-End PulseStream System Architecture.", width_in=5.7)

    add_heading_2("5.2 Functional Requirements")
    add_bullet("FR-1: Provide POST /api/v1/events to accept JSON clickstream events and return HTTP 202 Accepted.")
    add_bullet("FR-2: Reject malformed or out-of-range payloads with HTTP 422 using Pydantic schemas.")
    add_bullet("FR-3: Buffer queued events in an in-memory asyncio.Queue (default capacity 20,000) with task_done() tracking.")
    add_bullet("FR-4: Maintain lifetime totals and 60-second rolling metrics (EPS, rolling revenue, category/device counts).")
    add_bullet("FR-5: Provide GET /api/v1/metrics to fetch the latest snapshot on demand over REST.")
    add_bullet("FR-6: Push 1-second periodic snapshots and instant purchase updates to clients via /ws/analytics.")

    add_heading_2("5.3 Non-Functional Requirements")
    add_bullet("NFR-1 (Low Latency & Non-Blocking I/O): Ingestion responds immediately after queuing without waiting for dashboard rendering.")
    add_bullet("NFR-2 (Zero External Dependencies): Runs on pure Python without Docker, Redis, or an external database.")
    add_bullet("NFR-3 (Web Security): Escape/render dynamic fields using DOM textContent (preventing XSS) and restrict CORS origins.")
    add_bullet("NFR-4 (UI Stability): Throttle velocity chart redraws (~900ms) and cap live ticker DOM items to 25 cards.")

    add_heading_2("5.4 Module Description")
    add_bullet("data_generator/config.py & generator.py: Product catalog (24 items, INR prices), 12 Indian cities, weighted probabilities, and async httpx streamer.")
    add_bullet("backend/main.py: FastAPI app entry point, CORS setup, static dashboard serving, and lifespan startup/shutdown of background workers.")
    add_bullet("backend/app/core/config.py: Reads environment settings (window_seconds=60, broadcast_interval_seconds=1.0, queue_max_size=20000, max_ws_connections=100).")
    add_bullet("backend/app/models/event.py: Pydantic classes Location, EventPayload, IngestResponse, TickerItem, and MetricsSnapshot.")
    add_bullet("backend/app/services/queue.py & aggregator.py: In-memory asyncio.Queue helpers and LiveAnalyticsAggregator.")
    add_bullet("backend/app/api/events.py & websockets.py: REST routes, ConnectionManager, consumer worker, and 1-second broadcaster.")
    add_bullet("dashboard/index.html, styles.css, app.js: Dark-mode glassmorphic UI, WebSocket client with auto-reconnect, and Chart.js graphs.")

    add_heading_2("5.5 Data Flow Diagram (DFD)")
    add_p(
        "Fig. 3 shows both the Level 0 Context Diagram (overall inputs and outputs of PulseStream) and the Level 1 DFD "
        "(internal processes 1.0–4.0 and in-memory data stores D1–D3)."
    )
    add_figure("fig3_dfd.png", "Fig. 3. Data Flow Diagram (Level 0 Context & Level 1 Detailed DFD).", width_in=5.7)

    add_heading_2("5.6 UML Diagrams")
    add_p(
        "Fig. 4 presents the UML Sequence Diagram, showing the exact timeline of an event from HTTP POST ingestion to "
        "async queuing, sliding-window processing, instant purchase WebSocket push, and the 1-second periodic broadcast loop."
    )
    add_figure("fig4_uml_sequence.png", "Fig. 4. UML Sequence Diagram for Event Ingestion, Processing & Broadcast.", width_in=5.7)

    add_p(
        "Fig. 5 presents the UML Class Diagram, illustrating the core Pydantic models (Location, EventPayload, TickerItem, "
        "MetricsSnapshot, Settings) and service classes (LiveAnalyticsAggregator, ConnectionManager)."
    )
    add_figure("fig5_uml_class.png", "Fig. 5. UML Class Diagram for Core Data Models and Services.", width_in=5.7)

    add_heading_2("5.7 In-Memory State Store Design")
    add_p(
        "Instead of disk-based SQL tables, PulseStream uses three fast Python structures in RAM: (1) _sliding_window, "
        "a collections.deque holding (monotonic_time, EventPayload) pairs for the last 60 seconds; (2) recent_purchases, "
        "a bounded deque(maxlen=20) storing recent TickerItem cards; and (3) defaultdict counters for lifetime categories "
        "and devices."
    )

    add_heading_2("5.8 User Interface Design")
    add_p(
        "The browser dashboard (dashboard/index.html & app.js) shows four KPI cards (Gross Revenue in ₹ with 60s rolling "
        "subtext, Live Velocity EPS, Total Processed Events, and Purchase-to-View Ratio), a Chart.js EPS line chart, "
        "an Event Distribution panel (Views, Added to Cart, Completed Purchases), a Category Share doughnut chart, device "
        "badges, and a safe DOM-rendered Live Purchase Stream capped at 25 visible items."
    )

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 6: SYSTEM REQUIREMENTS
    # ==============================================================================
    add_heading_1("Chapter 6: System Requirements")

    add_heading_2("6.1 Hardware Requirements")
    add_p("Because PulseStream avoids heavy JVM or container engines, it runs comfortably on standard student laptops:")
    add_bullet("Processor: Dual-Core Intel Core i3 / AMD Ryzen 3 or higher.")
    add_bullet("Memory (RAM): 4 GB minimum (8 GB recommended for smooth multitasking with browser + IDE).")
    add_bullet("Storage: 500 MB free space for Python environment and dependencies.")

    add_heading_2("6.2 Software Requirements")
    add_table_caption("TABLE II: Hardware and Software Specifications")
    t2 = doc.add_table(rows=1, cols=2)
    style_table(
        t2,
        [2.85, 3.15],
        ["Hardware Specification", "Software Specification"],
        [
            ["CPU: Dual-Core 2.0 GHz or higher", "OS: Windows 10/11, Linux, or macOS"],
            ["RAM: 4 GB minimum (8 GB recommended)", "Language: Python 3.10+ (Developed on 3.13)"],
            ["Disk Space: 500 MB free", "Backend: FastAPI >= 0.110.0 & Uvicorn >= 0.28.0"],
            ["Network: Localhost (127.0.0.1:8000)", "Validation & Client: Pydantic >= 2.6.0, httpx >= 0.27.0"],
            ["Display: 1280 x 720 or higher", "Simulation & WS: Faker >= 24.0.0, websockets >= 12.0"],
            ["Browser: Chrome / Edge / Firefox", "Frontend: HTML5, CSS3, ES6 JavaScript, Chart.js 4.4.2"],
        ],
        center_first_col=False,
    )

    add_heading_2("6.3 Data and Resource Estimate")
    add_p(
        "Each simulated JSON event is small (a few hundred bytes). Keeping a 60-second window of events plus 20 recent "
        "purchase items in RAM takes only a few megabytes of memory during typical prototype rates (5 to 50 events/sec)."
    )

    add_heading_2("6.4 Feasibility and Estimated Cost")
    add_p(
        "Technical & Operational Feasibility: Uses standard Python virtual environments (.venv) and runs with two simple "
        "terminal commands. Economic Feasibility: Total software cost is ₹0.00 because every framework and library used "
        "is free and open-source."
    )

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 7: IMPLEMENTATION AND WORK PLAN
    # ==============================================================================
    add_heading_1("Chapter 7: Implementation and Work Plan")

    add_heading_2("7.1 Implementation Strategy")
    add_p(
        "The project is developed incrementally across five clear milestones: (1) Problem Study & Design, "
        "(2) FastAPI Ingestion & Validation, (3) In-Memory Queue & Sliding-Window Aggregator, (4) Synthetic Generator & "
        "Live Dashboard, and (5) Automated Testing & Semester VIII Evaluation."
    )

    add_heading_2("7.2 Module-wise Development Plan")
    add_bullet("Module 1 (Ingestion & Schemas): Implement backend/main.py, core/config.py, models/event.py, and api/events.py.")
    add_bullet("Module 2 (Queue & Aggregator): Build services/queue.py (asyncio.Queue + mark_event_done) and services/aggregator.py (60s deque + O(1) rolling revenue).")
    add_bullet("Module 3 (Generator & WebSockets): Build data_generator/ (Indian cities, INR prices, positive_rate validation) and api/websockets.py (ConnectionManager + workers).")
    add_bullet("Module 4 (Live Dashboard & Tests): Build dashboard/ (Chart.js + safe textContent ticker) and tests/test_pipeline.py.")

    add_heading_2("7.3 Testing Strategy")
    add_p(
        "Code quality is verified through the automated unittest suite (tests/test_pipeline.py) and live local runs "
        "using Uvicorn and the event generator at 5 to 10 events/second alongside the browser dashboard."
    )

    add_heading_2("7.4 Project Timeline and 3-Member Team Allocation")
    add_p(
        "Fig. 6 shows the six-month schedule across Semester VII (prototype build and automated tests) and Semester VIII "
        "(benchmarking and scaling extensions). TABLE III lists the work distribution across the 3 project members."
    )
    add_figure("fig6_gantt_timeline.png", "Fig. 6. Six-Month Project Schedule (3-Member Team).", width_in=5.65)

    add_table_caption("TABLE III: Work Breakdown and 3-Member Team Allocation")
    t3 = doc.add_table(rows=1, cols=3)
    style_table(
        t3,
        [1.8, 2.0, 2.2],
        ["Team Member", "Assigned Focus Area", "Key Deliverables"],
        [
            ["Member 1:\nTanay Sinha", "Backend API, Config & Validation", "FastAPI app, lifespan workers, /api/v1/events & /metrics routes, Pydantic EventPayload limits."],
            ["Member 2:\nRiyan Akbar", "In-Memory Queue, Aggregator & Testing", "asyncio.Queue with task_done(), 60s deque sliding window, O(1) rolling revenue, tests/test_pipeline.py."],
            ["Member 3:\nVaibhav Anand", "Data Generator, WebSockets & Dashboard", "Synthetic generator (12 Indian cities, INR), ConnectionManager, Chart.js & XSS-safe live ticker UI."],
            ["All 3 Members", "Integration & Documentation", "End-to-end verification, README, Project_Innovation.md, synopsis, and presentation."],
        ],
        center_first_col=False,
    )

    add_heading_2("7.5 Risk Assessment and Mitigation")
    add_bullet("Queue Overflow During Bursts: Mitigated by setting queue_max_size=20000 and awaiting space if full instead of silently dropping events.")
    add_bullet("Slow or Disconnected WebSocket Clients: ConnectionManager copies active sockets outside the lock, applies a 2-second send timeout, and drops stale clients.")
    add_bullet("Browser Freeze or XSS Injection: Chart updates are throttled (~900ms), ticker length is capped at 25 DOM nodes, and product names are rendered via textContent rather than innerHTML.")

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 8: EXPECTED RESULTS AND PERFORMANCE EVALUATION
    # ==============================================================================
    add_heading_1("Chapter 8: Expected Results and Performance Evaluation")

    add_heading_2("8.1 Expected Results")
    add_p(
        "PulseStream is designed to receive e-commerce events continuously, calculate 60-second rolling metrics and INR (₹) "
        "revenue in memory, and display updates on the browser dashboard without refreshing the page or querying a database."
    )

    add_heading_2("8.2 Implemented Verification and Evaluation Targets")
    add_p(
        "TABLE IV lists the core verification checks built into the Semester VII prototype alongside the performance "
        "evaluation targets planned for formal stress testing in Semester VIII."
    )
    add_table_caption("TABLE IV: Verification Matrix and Evaluation Criteria")
    t4 = doc.add_table(rows=1, cols=3)
    style_table(
        t4,
        [1.85, 2.25, 1.9],
        ["Feature / Metric", "How It Is Verified", "Semester VII Status"],
        [
            ["Payload Schema Validation", "POST /api/v1/events tests for valid 202 and invalid 422 inputs (bad type, negative price, oversized text, invalid date).", "Implemented in tests/test_pipeline.py"],
            ["60s Window Expiry & Rolling Revenue", "Mocked monotonic clock test advancing past 60s to confirm rolling revenue resets while lifetime total stays intact.", "Implemented in tests/test_pipeline.py"],
            ["Queue Backpressure & Task Tracking", "Async queue test confirming put() waits when full and consumer calls mark_event_done() in finally.", "Implemented in tests/test_pipeline.py"],
            ["WebSocket Limits & Stale Cleanup", "FakeWebSocket tests checking max_connections enforcement, broadcasts, and broken client removal.", "Implemented in tests/test_pipeline.py"],
            ["XSS-Safe Dashboard & Live Stream", "Safe DOM textContent ticker rendering + live generator runs at 5-10 EPS with Uvicorn and browser UI.", "Verified in live local prototype runs"],
            ["Formal High-Load Latency & CPU/RAM Benchmarks", "Timed stress harness measuring exact average/p95 latency, memory growth, and max EPS saturation.", "Planned for Semester VIII"],
        ],
        center_first_col=False,
    )

    add_heading_2("8.3 Comparative Evaluation")
    add_p("TABLE V compares PulseStream with traditional database polling and heavyweight distributed streaming stacks:")
    add_table_caption("TABLE V: Comparison Between Traditional Polling, Clusters, and PulseStream")
    t5 = doc.add_table(rows=1, cols=4)
    style_table(
        t5,
        [1.35, 1.55, 1.55, 1.55],
        ["Dimension", "Database Polling", "Kafka / Flink Cluster", "PulseStream (Option C)"],
        [
            ["Update Delivery", "Browser pulls every 5-30s via HTTP", "Push via downstream consumer service", "WebSocket push (1s refresh + instant purchase)"],
            ["External Software Needed", "RDBMS (MySQL / PostgreSQL)", "Kafka, ZooKeeper/KRaft, Flink/Spark, Docker", "None (100% Pure Python)"],
            ["Setup Effort", "Moderate (DB schema & queries)", "High (cluster configs & DevOps)", "Minimal (virtual env + 2 commands)"],
            ["Best Fit", "Simple small reports", "Massive enterprise scale", "Prototypes, learning, SME live dashboards"],
            ["Main Trade-Off", "Table locks & stale metrics", "High RAM/CPU & cloud cost", "In-memory only (resets on restart)"],
        ],
        center_first_col=False,
    )

    add_heading_2("8.4 Deliverables and Practical Applications")
    add_p(
        "Project deliverables include the FastAPI backend, synthetic Indian e-commerce generator, live Chart.js dashboard, "
        "automated test suite, documentation (README.md, Project_Innovation.md), and this synopsis."
    )
    add_bullet("Small & Medium E-Commerce Monitoring: Track live orders, popular categories, and mobile vs desktop traffic during sales.")
    add_bullet("Academic Learning Tool: Demonstrate real-time queues, sliding windows, and WebSockets on a normal laptop.")

    doc.add_page_break()

    # ==============================================================================
    # CHAPTER 9: CONCLUSION AND FUTURE SCOPE
    # ==============================================================================
    add_heading_1("Chapter 9: Conclusion and Future Scope")

    add_heading_2("9.1 Conclusion")
    add_p(
        "PulseStream shows that real-time e-commerce analytics does not always need a heavy distributed cluster or slow "
        "database polling. By combining FastAPI, Pydantic validation, an asyncio.Queue buffer, a 60-second "
        "collections.deque sliding window, and WebSocket push updates, the prototype delivers live insights in pure "
        "Python with zero external server setup."
    )

    add_heading_2("9.2 Key Contribution")
    add_p(
        "The project provides a clean, well-structured, open-source baseline tailored with Indian e-commerce data and INR "
        "formatting, along with verified input guards, incremental O(1) rolling revenue tracking, and safe browser rendering."
    )

    add_heading_2("9.3 Current Limitations")
    add_p(
        "Because data is stored only in RAM, restarting the backend clears active metrics and sliding-window history. "
        "Throughput is also limited to a single host machine and single FastAPI worker process."
    )

    add_heading_2("9.4 Future Scope")
    add_bullet("Semester VIII Benchmarking: Measure sustained throughput, p95 latency, and memory footprint across higher event rates.")
    add_bullet("Option B Upgrade (Redis Pub/Sub): Replace the in-process asyncio.Queue with Redis channels to support multiple backend workers.")
    add_bullet("Option A Upgrade (Apache Kafka + Persistent Storage): Add durable event logs and historical database storage while keeping the same dashboard API.")
    add_bullet("Alternate UI / Alert Rules: Support a Python-only Streamlit UI option and automated alerts for sudden traffic drops or spikes.")

    doc.add_page_break()

    # ==============================================================================
    # REFERENCES
    # ==============================================================================
    add_heading_1("References")
    references = [
        "[1] B. Babcock, S. Babu, M. Datar, R. Motwani, and J. Widom, “Models and issues in data stream systems,” in Proc. 21st ACM PODS, Madison, WI, USA, 2002, pp. 1–16.",
        "[2] M. Stonebraker, U. Çetintemel, and S. Zdonik, “The 8 requirements of real-time stream processing,” ACM SIGMOD Record, vol. 34, no. 4, pp. 42–47, Dec. 2005.",
        "[3] J. Kreps, N. Narkhede, and J. Rao, “Kafka: A distributed messaging system for log processing,” in Proc. NetDB Workshop, Athens, Greece, 2011, pp. 1–7.",
        "[4] P. Carbone, A. Katsifodimos, S. Ewen, V. Markl, S. Haridi, and K. Tzoumas, “Apache Flink: Stream and batch processing in a single engine,” IEEE Data Engineering Bulletin, vol. 38, no. 4, pp. 28–38, Dec. 2015.",
        "[5] M. Zaharia, T. Das, H. Li, T. Hunter, S. Shenker, and I. Stoica, “Discretized streams: Fault-tolerant streaming computation at scale,” in Proc. 24th ACM SOSP, Farmington, PA, USA, 2013, pp. 423–438.",
        "[6] B. Gedik, “Partitioning functions for stateful data parallelism in stream processing,” IEEE Transactions on Big Data, vol. 1, no. 4, pp. 134–147, Dec. 2015.",
        "[7] I. Fette and A. Melnikov, “The WebSocket Protocol,” IETF RFC 6455, Dec. 2011. [Online]. Available: https://www.rfc-editor.org/rfc/rfc6455",
        "[8] S. Ramirez, “FastAPI: Modern, fast web framework for building APIs with Python,” 2020. [Online]. Available: https://fastapi.tiangolo.com/",
        "[9] M. Kleppmann, Designing Data-Intensive Applications, 1st ed. Sebastopol, CA, USA: O'Reilly Media, 2017.",
        "[10] Python Software Foundation, “asyncio — Asynchronous I/O and collections.deque,” Python 3 Documentation. [Online]. Available: https://docs.python.org/3/library/asyncio.html",
    ]
    for ref in references:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.35
        p.paragraph_format.space_after = Pt(5)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"Successfully generated: {out_path.resolve()}")


if __name__ == "__main__":
    default_base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Generate PulseStream PROJECT_SYNOPSIS.docx")
    parser.add_argument("--diagrams-dir", type=Path, default=default_base / "diagrams")
    parser.add_argument("--out", type=Path, default=default_base / "PROJECT_SYNOPSIS.docx")
    args = parser.parse_args()
    create_synopsis_document(args.diagrams_dir, args.out)
