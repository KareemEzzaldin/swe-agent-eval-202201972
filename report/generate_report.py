from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

REPORT_DIR = Path(__file__).resolve().parent
FIG1_PATH = REPORT_DIR / "fig1_architecture.png"
FIG2_PATH = REPORT_DIR / "fig2_steps_comparison.png"
FIG3_PATH = REPORT_DIR / "fig3_proxy_interventions.png"
PDF_PATH = REPORT_DIR / "report.pdf"


def generate_figures():
    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 8.5,
        "axes.titlesize": 9.5,
        "axes.labelsize": 8.5,
    })

    # Figure 1: System Architecture Diagram
    fig, ax = plt.subplots(figsize=(6.4, 2.2), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3.2)
    ax.axis("off")

    boxes = [
        (0.2, 0.9, 1.9, 1.4, "Task Manifests\n(SWE-bench + Click PRs)\n[Exact base_commit]", "#e8eef5", "#1f4e78"),
        (2.5, 0.9, 2.1, 1.4, "OpenHands SDK v1.36\nDocker Sandbox\n(/workspace mounted)", "#e8eef5", "#1f4e78"),
        (5.0, 0.9, 2.2, 1.4, "FastAPI Proxy (:8000)\nJSON Promotion, Tool\nRemap & Schema Fix", "#fdf2e9", "#b9770e"),
        (7.6, 0.9, 2.2, 1.4, "Local Ollama (:11434)\nqwen2.5-coder:7b\n(16K / 32K, temp=0.0)", "#eafaf1", "#1e8449"),
    ]
    for x, y, w, h, label, fc, ec in boxes:
        rect = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08", facecolor=fc, edgecolor=ec, linewidth=1.2)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=7.5, fontweight="bold", color="#111111")

    arrows = [
        (2.15, 1.6, 2.45, 1.6, ""),
        (4.65, 1.78, 4.95, 1.78, "Req"),
        (4.95, 1.42, 4.65, 1.42, "Fixed"),
        (7.25, 1.78, 7.55, 1.78, "API"),
        (7.55, 1.42, 7.25, 1.42, "Raw"),
    ]
    for x1, y1, x2, y2, txt in arrows:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", lw=1.1, color="#333333"))
        if txt:
            ax.text((x1 + x2) / 2, y1 + (0.14 if y1 > 1.6 else -0.24), txt, ha="center", va="center", fontsize=6.5, color="#444444")

    ax.text(5.0, 2.85, "Containerized Local SWE Evaluation & Protocol-Repair Pipeline", ha="center", va="center", fontsize=9.5, fontweight="bold")
    ax.text(5.0, 0.32, "Post-Run Harness: Applies candidate git diff + ground-truth test_patch inside python:3.11-slim -> pytest Pass@1",
            ha="center", va="center", fontsize=7.2, style="italic", color="#333333")

    fig.tight_layout()
    fig.savefig(FIG1_PATH, dpi=300)
    plt.close(fig)

    # Figure 2: Per-instance execution steps (Baseline 16K/32K vs Proxy Intervention)
    tasks = [
        "django-13033",
        "django-13447",
        "sklearn-10949",
        "sklearn-25747",
        "click-pr-3877",
        "click-pr-3902",
        "click-pr-3920",
        "click-pr-3924",
    ]
    baseline_steps = [1, 1, 1, 1, 1, 1, 1, 1]
    intervention_steps = [8, 5, 35, 34, 36, 35, 9, 12]

    x = np.arange(len(tasks))
    width = 0.38

    fig, ax = plt.subplots(figsize=(6.4, 2.8), dpi=300)
    ax.bar(x - width / 2, baseline_steps, width, label="Baseline (16K & 32K)", color="#7f8c8d", edgecolor="black", linewidth=0.5)
    b2 = ax.bar(x + width / 2, intervention_steps, width, label="Proxy Intervention (16K)", color="#1f4e78", edgecolor="black", linewidth=0.5)

    ax.set_ylabel("Agent Interaction Steps")
    ax.set_title("Per-Instance Trajectory Depth: Baseline vs. Reliability Proxy")
    ax.set_xticks(x)
    ax.set_xticklabels(tasks, rotation=28, ha="right", fontsize=8)
    ax.set_ylim(0, 42)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(frameon=True, fontsize=8, loc="upper left")

    for bar in b2:
        h = bar.get_height()
        ax.annotate(f"{h}", xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 2), textcoords="offset points", ha="center", fontsize=7.5, fontweight="bold")

    fig.tight_layout()
    fig.savefig(FIG2_PATH, dpi=300)
    plt.close(fig)

    # Figure 3: Proxy Intervention Breakdown & Post-Intervention Termination Modes
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.5), dpi=300)

    kinds = ["Leaked JSON\nPromoted", "Hallucinated Tool\nRemapped", "Missing Arg\nInjected"]
    counts = [36, 9, 1]
    colors1 = ["#1f4e78", "#2e75b6", "#5b9bd5"]
    bars = ax1.bar(kinds, counts, color=colors1, width=0.50, edgecolor="black", linewidth=0.5)
    ax1.set_title("Proxy Protocol Repairs (N = 46)")
    ax1.set_ylabel("Intercept Count")
    ax1.set_ylim(0, 43)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for b in bars:
        h = b.get_height()
        ax1.annotate(f"{h}", xy=(b.get_x() + b.get_width() / 2, h),
                     xytext=(0, 2), textcoords="offset points", ha="center", fontsize=8, fontweight="bold")

    term_labels = ["Max Iter Budget\n(63 events)", "Stuck Loop\nDetected", "Premature Text\nSummary"]
    term_counts = [4, 2, 2]
    colors2 = ["#c0392b", "#e67e22", "#95a5a6"]
    bars2 = ax2.bar(term_labels, term_counts, color=colors2, width=0.50, edgecolor="black", linewidth=0.5)
    ax2.set_title("Post-Proxy Termination Causes (N = 8)")
    ax2.set_ylabel("Task Count")
    ax2.set_ylim(0, 5)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    for b in bars2:
        h = b.get_height()
        ax2.annotate(f"{h}/8", xy=(b.get_x() + b.get_width() / 2, h),
                     xytext=(0, 2), textcoords="offset points", ha="center", fontsize=8, fontweight="bold")

    fig.tight_layout()
    fig.savefig(FIG3_PATH, dpi=300)
    plt.close(fig)


def build_pdf():
    generate_figures()

    doc = BaseDocTemplate(
        str(PDF_PATH),
        pagesize=letter,
        leftMargin=0.62 * inch,
        rightMargin=0.62 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="Empirical Evaluation and Protocol-Level Reliability Engineering for Local SWE Agents",
        author="Kareem Ezzaldin (202201972)",
    )

    page_w, page_h = letter
    usable_w = page_w - doc.leftMargin - doc.rightMargin
    usable_h = page_h - doc.topMargin - doc.bottomMargin
    gutter = 0.22 * inch
    col_w = (usable_w - gutter) / 2.0

    title_h = 1.45 * inch
    bottom_h = usable_h - title_h - 0.08 * inch

    frame_title = Frame(
        doc.leftMargin, doc.bottomMargin + bottom_h + 0.08 * inch, usable_w, title_h,
        id="title_frame", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )
    frame_p1_left = Frame(
        doc.leftMargin, doc.bottomMargin, col_w, bottom_h,
        id="p1_left", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )
    frame_p1_right = Frame(
        doc.leftMargin + col_w + gutter, doc.bottomMargin, col_w, bottom_h,
        id="p1_right", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )
    frame_left = Frame(
        doc.leftMargin, doc.bottomMargin, col_w, usable_h,
        id="left", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )
    frame_right = Frame(
        doc.leftMargin + col_w + gutter, doc.bottomMargin, col_w, usable_h,
        id="right", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )

    def draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Times-Roman", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawCentredString(
            page_w / 2.0,
            0.40 * inch,
            f"SW403: Modern Software Engineering — Kareem Ezzaldin (ID: 202201972)   |   Page {doc_obj.page}",
        )
        canvas.restoreState()

    doc.addPageTemplates([
        PageTemplate(id="FirstPage", frames=[frame_title, frame_p1_left, frame_p1_right], onPage=draw_footer),
        PageTemplate(id="TwoCol", frames=[frame_left, frame_right], onPage=draw_footer),
    ])

    title_style = ParagraphStyle("IEEETitle", fontName="Times-Bold", fontSize=15.5, leading=18.5, alignment=TA_CENTER, spaceAfter=6)
    author_style = ParagraphStyle("IEEEAuthor", fontName="Times-Roman", fontSize=10, leading=12.5, alignment=TA_CENTER, spaceAfter=8)
    sec_style = ParagraphStyle("IEEESection", fontName="Times-Bold", fontSize=10, leading=12, alignment=TA_CENTER, spaceBefore=9, spaceAfter=4)
    subsec_style = ParagraphStyle("IEEESubsection", fontName="Times-Italic", fontSize=9.5, leading=11.5, alignment=TA_LEFT, spaceBefore=6, spaceAfter=2.5)
    body_style = ParagraphStyle("IEEEBody", fontName="Times-Roman", fontSize=9.2, leading=11.6, alignment=TA_JUSTIFY, spaceAfter=5)
    abstract_style = ParagraphStyle("IEEEAbstract", fontName="Times-Roman", fontSize=8.7, leading=10.8, alignment=TA_JUSTIFY, spaceAfter=5)
    code_style = ParagraphStyle("IEEECode", fontName="Courier", fontSize=7.4, leading=9.2, alignment=TA_LEFT, leftIndent=6, rightIndent=4, backColor=colors.HexColor("#f4f6f9"), spaceBefore=3, spaceAfter=4)
    caption_style = ParagraphStyle("IEEECaption", fontName="Times-Italic", fontSize=8.2, leading=10, alignment=TA_CENTER, spaceBefore=2, spaceAfter=6)

    story = []

    # Header
    story.append(Paragraph(
        "Empirical Evaluation and Protocol-Level Reliability Engineering<br/>for Local Containerized Software Engineering Agents",
        title_style,
    ))
    story.append(Paragraph(
        "Kareem Ezzaldin (Student ID: 202201972)<br/>"
        "<i>Department of Computer Science, Zewail City of Science and Technology</i><br/>"
        "SW403: Modern Software Engineering — Fall 2026",
        author_style,
    ))
    story.append(NextPageTemplate("TwoCol"))

    # Abstract
    story.append(Paragraph(
        "<b><i>Abstract</i>—Autonomous software engineering (SWE) agents promise end-to-end issue resolution, "
        "yet deploying them over resource-constrained local large language models (LLMs) introduces severe execution reliability challenges. "
        "This paper presents a deterministic evaluation harness pairing OpenHands SDK v1.36.0 with a locally hosted quantized model "
        "(<i>qwen2.5-coder:7b</i> via Ollama) across eight real-world Python tasks: four SWE-bench issues (<i>django</i>, <i>scikit-learn</i>) "
        "and four recently merged pull requests from <i>pallets/click</i>. Under baseline configurations at both 16K and 32K context lengths, "
        "the agent achieves 0.00% Pass@1 and terminates prematurely at Step 1 across all tasks. Trajectory forensics reveal that 100% of baseline "
        "failures stem from OpenAI tool-call serialization leakage—emitting raw JSON tool invocations inside plain-text assistant messages "
        "with <i>tool_calls=null</i>—compounded by hallucinated tool names (<i>think</i>) and omitted schema parameters. To remediate this without "
        "retraining model weights, we engineer a FastAPI reliability proxy middleware that intercepts chat completions, promotes leaked JSON payloads "
        "into structured tool calls, remaps non-existent tools, and repairs malformed schemas. Across 8 tasks, the proxy executes 46 automated repairs, "
        "increasing mean agent interaction depth by 21.75x (from 1.00 to 21.75 steps) and shifting the primary failure bottleneck from protocol "
        "collapse to multi-step exploration horizon limits.</b>",
        abstract_style,
    ))
    story.append(Paragraph(
        "<b><i>Index Terms</i>—Autonomous SWE Agents, OpenHands SDK, Local LLMs, Tool-Call Serialization, Reliability Middleware, SWE-bench.</b>",
        abstract_style,
    ))

    # Section I
    story.append(Paragraph("I. INTRODUCTION AND MOTIVATION", sec_style))
    story.append(Paragraph(
        "Autonomous software engineering (SWE) agents extend code-generation language models with iterative environment interaction—allowing them "
        "to inspect repository trees, execute shell diagnostics, edit multi-file codebases, and verify candidate patches against unit test suites. "
        "While frontier proprietary models achieve strong resolve rates on benchmarks such as SWE-bench, real-world enterprise deployments frequently "
        "mandate local execution due to intellectual property privacy, air-gapped infrastructure, and predictable inference budgets.",
        body_style,
    ))
    story.append(Paragraph(
        "Deploying agent scaffolds like OpenHands over quantized 7B-parameter local models exposes a critical gap between benchmark assumptions "
        "and runtime reality. Agent frameworks rely on strict OpenAI-compatible function-calling contracts: every environment action must be "
        "emitted inside a structured <i>tool_calls</i> array matching registered JSON schemas. When a local inference engine emits plain-text "
        "responses or malformed schemas, the agent loop collapses before performing a single repository inspection.",
        body_style,
    ))
    story.append(Paragraph(
        "In this work, we construct a fully deterministic, containerized evaluation harness and conduct an empirical root-cause investigation "
        "across historical SWE-bench tasks and post-cutoff open-source pull requests. Rather than treating failed runs solely as binary Pass@1 "
        "scores, we instrument trajectory event streams to build a step-indexed failure taxonomy and validate a non-invasive FastAPI protocol-repair "
        "proxy that restores multi-turn tool execution.",
        body_style,
    ))

    # Section II
    story.append(Paragraph("II. SYSTEM ARCHITECTURE AND HARNESS DESIGN", sec_style))
    story.append(Paragraph("A. Four-Layer Containerized Architecture", subsec_style))
    story.append(Paragraph(
        "As illustrated in Fig. 1, our evaluation pipeline separates task orchestration, sandboxed agent execution, protocol mediation, and "
        "ground-truth verification into four reproducible modules:",
        body_style,
    ))
    story.append(Paragraph(
        "• <b>Deterministic Manifest Controller (<i>manifests/</i>):</b> Selects four SWE-bench tasks via fixed random seed (<i>seed=202201972</i>) "
        "and queries the GitHub REST API to extract four recently merged bug-fix pull requests from <i>pallets/click</i>, separating source edits "
        "from ground-truth <i>test_patch</i> diffs.<br/>"
        "• <b>Headless OpenHands SDK Sandbox (<i>harness/agent_runner.py</i>):</b> Launches ephemeral containers from "
        "<i>docker.openhands.dev/openhands/openhands:latest</i> (SDK v1.36.0) with each repository checked out at its exact <i>base_commit</i> "
        "and mounted at <i>/workspace</i>. Only non-browser CLI tools (<i>terminal</i>, <i>file_editor</i>, <i>task_tracker</i>) are enabled.<br/>"
        "• <b>Protocol Reliability Proxy (<i>intervention/proxy_server.py</i>):</b> An asynchronous FastAPI reverse proxy listening on port 8000 "
        "that intercepts OpenAI <i>/v1/chat/completions</i> responses from Ollama (port 11434) and normalizes tool invocations.<br/>"
        "• <b>Isolated Patch Evaluator (<i>harness/run_eval.py</i>):</b> Captures candidate <i>git diff</i> outputs, applies both candidate and "
        "ground-truth test patches inside fresh <i>python:3.11-slim</i> containers, and executes targeted <i>pytest</i> commands with a 300s timeout.",
        body_style,
    ))

    story.append(Image(str(FIG1_PATH), width=3.55 * inch, height=1.22 * inch))
    story.append(Paragraph("Fig. 1. End-to-end containerized evaluation harness and FastAPI protocol-repair proxy architecture.", caption_style))

    story.append(Paragraph("B. Deterministic Environment Fingerprint", subsec_style))
    story.append(Paragraph(
        "All experiments ran on Windows 11 with a WSL2 Docker backend (Docker Engine v29.10.1, build <i>c48360f</i>) and Ollama v0.32.9. "
        "To guarantee deterministic decoding across runs, custom Modelfiles fixed <i>temperature=0.0</i>, <i>top_p=1.0</i>, and <i>seed=202201972</i> "
        "on top of base weights <i>qwen2.5-coder:7b</i> (4.7 GB, digest <i>dae161e27b0e</i>). Two context variants were compiled: "
        "<b>swe-agent-16k</b> (digest <i>ee2a866ded48</i>, <i>num_ctx=16384</i>) and <b>swe-agent-32k</b> (digest <i>095b7f047892</i>, "
        "<i>num_ctx=32768</i>). Each agent episode enforced <i>max_iteration_per_run=30</i> with OpenHands stuck-loop detection enabled.",
        body_style,
    ))

    # Section III
    story.append(Paragraph("III. DUAL-TRACK EVALUATION WORKLOAD", sec_style))
    story.append(Paragraph(
        "Evaluating solely on static public benchmarks risks data contamination, where an LLM recalls memorized patches rather than "
        "reasoning over unfamiliar code. Our workload therefore pairs four canonical SWE-bench issues with four live post-cutoff pull requests "
        "from <b>pallets/click</b> (&gt;15,000 GitHub stars):",
        body_style,
    ))
    story.append(Paragraph(
        "1) <b>django__django-13033 (Benchmark):</b> Self-referencing foreign keys trigger unexpected descending sort order and redundant SQL joins.<br/>"
        "2) <b>django__django-13447 (Benchmark):</b> Admin <i>build_app_dict</i> omits the model class object from serialized context dictionaries.<br/>"
        "3) <b>scikit-learn__scikit-learn-10949 (Benchmark):</b> <i>check_array</i> fails to emit <i>DataConversionWarning</i> for pandas DataFrames with object dtype.<br/>"
        "4) <b>scikit-learn__scikit-learn-25747 (Benchmark):</b> <i>FeatureUnion</i> with pandas transform output fails when transformers return modified index lengths.<br/>"
        "5) <b>pallets__click-pr-3877, pr-3902, pr-3920, pr-3924 (Real-World):</b> Four merged bug-fix pull requests verified to modify both core Python modules and <i>pytest</i> test suites.",
        body_style,
    ))

    # Section IV
    story.append(Paragraph("IV. BASELINE RESULTS AND CONTEXT ABLATION", sec_style))
    story.append(Paragraph(
        "Table I reports aggregate metrics across all three experimental conditions. Under the <b>16K Baseline</b>, the agent recorded "
        "<b>0.00% Pass@1 (0/8)</b>, producing 0-byte diffs on every task. Notably, every single episode terminated after exactly <b>1.00 step</b> "
        "(consuming 59,404 prompt tokens and 364 completion tokens across all 8 tasks, with a mean wall-clock latency of 16.09s).",
        body_style,
    ))
    story.append(Paragraph(
        "A common hypothesis when local agents stall on long system prompts (which exceed 7,000 tokens in OpenHands due to tool schemas and "
        "repository instructions) is KV-cache or context-window exhaustion. To test this, we performed a controlled ablation doubling <i>num_ctx</i> "
        "to 32,768 tokens (<b>swe-agent-32k</b>). As shown in Table I and Table II, the 32K model exhibited identical premature termination: "
        "<b>0.00% Pass@1</b>, <b>1.00 mean step</b>, and nearly identical token counts (59,807 total tokens; 14.90s mean latency). This confirms "
        "that baseline collapse is invariant to context length and stems from an interface-level protocol defect.",
        body_style,
    ))

    t1_data = [
        ["Configuration", "Pass@1", "Mean\nSteps", "Prompt\nTokens", "Comp.\nTokens", "Mean\nLatency"],
        ["Baseline (16K)", "0.00% (0/8)", "1.00", "59,404", "364", "16.09s"],
        ["Ablation (32K)", "0.00% (0/8)", "1.00", "59,443", "364", "14.90s"],
        ["Proxy Intervention (16K)", "0.00% (0/8)", "21.75", "1,342,278", "3,396", "34.46s"],
    ]
    t1 = Table(t1_data, colWidths=[1.22 * inch, 0.62 * inch, 0.42 * inch, 0.52 * inch, 0.44 * inch, 0.46 * inch])
    t1.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e78")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f8")]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(Spacer(1, 3))
    story.append(t1)
    story.append(Paragraph("TABLE I: Aggregate Evaluation Metrics Across Baseline (16K), Ablation (32K), and Proxy Intervention.", caption_style))

    # Section V
    story.append(Paragraph("V. STEP-INDEXED FAILURE-MODE TAXONOMY", sec_style))
    story.append(Paragraph(
        "Inspecting the serialized OpenHands SDK event logs (<i>results/baseline/*.json</i>) revealed three distinct failure sub-modes occurring "
        "deterministically at <b>Step 1</b> across all eight instances:",
        body_style,
    ))
    story.append(Paragraph(
        "<b>1) Plain-Text Tool-Call Serialization Leakage (8/8 tasks):</b> Instead of populating the OpenAI <i>message.tool_calls</i> array, "
        "<i>qwen2.5-coder:7b</i> emitted raw JSON strings inside <i>message.content</i> while leaving <i>tool_calls: null</i>. OpenHands SDK "
        "interpreted the assistant turn as a final conversational answer and immediately halted execution. An exact trace from "
        "<i>django__django-13033.json</i> (Step 1) illustrates this defect:",
        body_style,
    ))
    story.append(Paragraph(
        "\"llm_message\": {\"role\": \"assistant\", \"tool_calls\": null,<br/>"
        "  \"content\": [{\"type\": \"text\", \"text\": \"{\\\"name\\\": \\\"think\\\",<br/>"
        "  \\\"arguments\\\": {\\\"thought\\\": \\\"The issue appears to be...\\\"}}\"}]}",
        code_style,
    ))
    story.append(Paragraph(
        "<b>2) Hallucinated Non-Existent Tool (5/8 tasks):</b> In <i>django__django-13033</i>, <i>scikit-learn__scikit-learn-10949</i>, "
        "<i>scikit-learn__scikit-learn-25747</i>, <i>pallets__click-pr-3877</i>, and <i>pallets__click-pr-3924</i>, the model attempted to invoke "
        "an unregistered tool named <i>\"think\"</i>—a carryover from reasoning-oriented training templates absent from OpenHands' tool spec.<br/>"
        "<b>3) Missing Mandatory Schema Discriminator (1/8 tasks):</b> In <i>pallets__click-pr-3920.json</i> (Step 1), the model selected the "
        "valid <i>file_editor</i> tool but omitted its required <i>\"command\"</i> parameter:",
        body_style,
    ))
    story.append(Paragraph(
        "{\"name\": \"file_editor\", \"arguments\": {\"path\": \"/workspace/setup.py\"}}",
        code_style,
    ))

    t2_data = [
        ["Instance ID", "16K / 32K\nTokens", "Step-1 Failure Subtype", "Proxy\nSteps", "Proxy\nTokens", "Post-Proxy Stop"],
        ["django-13033", "7,928", "Leak + 'think' tool", "8", "32,738", "Stuck loop (10 ev)"],
        ["django-13447", "6,951", "Leak ('file_editor')", "5", "21,130", "Text summary (7 ev)"],
        ["sklearn-10949", "7,376", "Leak + 'think' tool", "35", "254,720", "Max iter (63 ev)"],
        ["sklearn-25747", "8,705", "Leak + 'think' tool", "34", "290,609", "Max iter (63 ev)"],
        ["click-pr-3877", "7,396", "Leak + 'think' tool", "36", "257,200", "Max iter (63 ev)"],
        ["click-pr-3902", "7,387", "Leak ('file_editor')", "35", "405,011", "Max iter (63 ev)"],
        ["click-pr-3920", "6,942", "Leak + missing 'command'", "9", "39,557", "Text summary (11 ev)"],
        ["click-pr-3924", "7,083", "Leak + 'think' tool", "12", "44,709", "Stuck loop (14 ev)"],
    ]
    t2 = Table(t2_data, colWidths=[0.82 * inch, 0.48 * inch, 0.96 * inch, 0.34 * inch, 0.48 * inch, 0.62 * inch])
    t2.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
        ("FONTSIZE", (0, 0), (-1, -1), 6.6),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e78")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ALIGN", (3, 0), (4, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f8")]),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    story.append(Spacer(1, 3))
    story.append(t2)
    story.append(Paragraph("TABLE II: Per-Instance Baseline Failure Taxonomy and Post-Intervention Trajectory Expansion.", caption_style))

    # Section VI
    story.append(Paragraph("VI. PROTOCOL-REPAIR PROXY INTERVENTION", sec_style))
    story.append(Paragraph("A. Middleware Normalization Rules", subsec_style))
    story.append(Paragraph(
        "To resolve protocol incompatibilities without fine-tuning model weights, we placed an asynchronous FastAPI proxy between OpenHands "
        "and Ollama. Every completion payload is inspected and transformed via three deterministic rules logged to <i>proxy_interventions.jsonl</i>:",
        body_style,
    ))
    story.append(Paragraph(
        "• <b>Rule 1 — Leaked JSON Promotion:</b> When <i>tool_calls</i> is null and <i>message.content</i> contains a JSON object with a "
        "<i>\"name\"</i> key, the proxy repairs syntax via <i>json_repair</i>, constructs a valid OpenAI <i>tool_calls</i> list, sets "
        "<i>content=null</i>, and rewrites <i>finish_reason=\"tool_calls\"</i>.<br/>"
        "• <b>Rule 2 — Hallucinated Tool Remapping:</b> Invocations targeting unknown tools (such as <i>\"think\"</i>) are transparently remapped "
        "to a safe <i>terminal</i> echo action so the model's reasoning turn produces an <i>ObservationEvent</i> and keeps the loop alive.<br/>"
        "• <b>Rule 3 — Schema Parameter Inference:</b> Calls to <i>file_editor</i> lacking a <i>\"command\"</i> field are repaired by inferring "
        "<i>\"str_replace\"</i> (if <i>old_str</i> exists), <i>\"create\"</i> (if <i>file_text</i> exists), or <i>\"view\"</i> otherwise.",
        body_style,
    ))

    story.append(Image(str(FIG2_PATH), width=3.55 * inch, height=1.55 * inch))
    story.append(Paragraph("Fig. 2. Per-instance trajectory step depth before and after FastAPI proxy middleware deployment.", caption_style))

    story.append(Paragraph("B. Empirical Impact and Bottleneck Shift", subsec_style))
    story.append(Paragraph(
        "Re-running all eight tasks through the proxy triggered <b>46 automated protocol repairs</b>: <b>36 leaked tool-call promotions</b> "
        "(78.3%), <b>9 hallucinated tool remappings</b> (19.6%), and <b>1 missing parameter injection</b> (2.2%). As shown in Fig. 2 and Table II, "
        "mean agent interaction depth increased by <b>21.75x</b> (from 1.00 to 21.75 steps), expanding trajectories from 2 events to up to "
        "63 SDK events per episode. Amortized wall-clock latency dropped from 16.09s/step to <b>1.58s/step</b> (34.46s mean total across 21.75 steps).",
        body_style,
    ))

    story.append(Image(str(FIG3_PATH), width=3.55 * inch, height=1.38 * inch))
    story.append(Paragraph("Fig. 3. Distribution of automated proxy repairs (left) and post-intervention termination causes (right).", caption_style))

    story.append(Paragraph(
        "Although Pass@1 remained 0.00%, Fig. 3 (right) shows that the proxy completely eliminated Step-1 protocol collapse and shifted "
        "the system bottleneck to multi-hop reasoning capacity: 4/8 tasks utilized the full 30-iteration exploration budget (63 events) navigating "
        "source files, 2/8 halted via OpenHands stuck-loop detection after repeating identical shell queries, and 2/8 exited mid-exploration "
        "after emitting a natural-language progress summary.",
        body_style,
    ))

    # Section VII
    story.append(Paragraph("VII. THREATS TO VALIDITY AND ENGINEERING LESSONS", sec_style))
    story.append(Paragraph(
        "<b>Internal Validity:</b> Every evaluation run executed <i>git reset --hard</i> and <i>git clean -fd</i> prior to container mounting, "
        "preventing state leakage across runs. OpenHands logged a non-fatal warning regarding missing <i>tmux</i> inside the container, falling "
        "back to subprocess bash execution; all stateless shell commands and file edits executed deterministically.<br/>"
        "<b>External Validity &amp; Future Work:</b> Our results demonstrate that protocol-level middleware is necessary—but not alone sufficient—"
        "for 7B quantized models to solve complex multi-file bugs. Pairing our proxy architecture with larger local models (14B–32B) or "
        "injecting a structured repository map in Step 1 represents a direct path to converting multi-step exploration into verified patches.",
        body_style,
    ))

    # References
    story.append(Paragraph("REFERENCES", sec_style))
    refs = [
        "[1] C. E. Jimenez et al., \"SWE-bench: Can Language Models Resolve Real-World GitHub Issues?\" in <i>Proc. ICLR</i>, 2024.",
        "[2] X. Wang et al., \"OpenHands: An Open Platform for AI Software Developers as Generalist Agents,\" <i>arXiv:2407.16741</i>, 2024.",
        "[3] B. Hui et al., \"Qwen2.5-Coder Technical Report,\" <i>arXiv:2409.12186</i>, 2024.",
        "[4] J. Yang et al., \"SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering,\" in <i>Proc. NeurIPS</i>, 2024.",
    ]
    for r in refs:
        story.append(Paragraph(r, abstract_style))

    doc.build(story)
    print(f"Successfully generated expanded IEEE PDF report at: {PDF_PATH}")


if __name__ == "__main__":
    build_pdf()