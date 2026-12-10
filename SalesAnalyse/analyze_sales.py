import csv
import json
from collections import defaultdict
from datetime import datetime
from html import escape
from math import cos, pi, sin
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
with (BASE_DIR / "config.json").open(encoding="utf-8") as config_file:
    CONFIG = json.load(config_file)


def configured_path(value):
    path = Path(value)
    return path if path.is_absolute() else BASE_DIR / path


SOURCE = configured_path(CONFIG["paths"]["source"])
CLEAN_OUTPUT = configured_path(CONFIG["paths"]["clean_output"])
CHART_OUTPUT = configured_path(CONFIG["paths"]["chart_output"])
DASHBOARD_OUTPUT = configured_path(CONFIG["paths"]["dashboard_output"])

CLEANING_CONFIG = CONFIG["cleaning"]
DATE_FORMATS = CLEANING_CONFIG["date_formats"]
NUMBER_WORDS = CLEANING_CONFIG["number_words"]
NUMERIC_QUANTITY_TEXT = set(CLEANING_CONFIG["numeric_quantity_text"])
PRODUCT_CATEGORIES = CLEANING_CONFIG["product_categories"]
INFERRED_ORDER_ID = CLEANING_CONFIG["inferred_order_id"]
INFERRED_ORDER_DATE = CLEANING_CONFIG["inferred_order_date"]

OUTPUT_CONFIG = CONFIG["outputs"]
CLEANED_FIELDNAMES = OUTPUT_CONFIG["cleaned_fieldnames"]
CHARTS = OUTPUT_CONFIG["charts"]


def clean_text(value):
    # Remove extra whitespace and safely handle missing values.
    return " ".join((value or "").strip().split())


def normalize_date(value):
    # Convert supported date formats to ISO format (YYYY-MM-DD).
    value = clean_text(value)
    if not value:
        return ""

    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(value, date_format).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def normalize_quantity(value):
    # Convert number words or numeric text into a positive integer.
    value = clean_text(value).lower()
    if value in NUMBER_WORDS:
        return NUMBER_WORDS[value]

    try:
        quantity = int(value)
        return quantity if quantity > 0 else None
    except (ValueError, TypeError):
        return None


def normalize_price(value):
    # Remove the pound symbol and convert valid prices to positive floats.
    value = clean_text(value).replace("£", "").replace(",", "")
    try:
        price = float(value)
        return price if price > 0 else None
    except (ValueError, TypeError):
        return None


def title_case(value):
    # Standardize names while preserving the USB-C product formatting.
    value = clean_text(value)
    if not value:
        return ""
    return " ".join("USB-C" if word.upper() == "USB-C" else word.capitalize()
                    for word in value.split())


def infer_category(product, category):
    # Prefer an existing category and infer only for known products.
    supplied = title_case(category)
    if supplied:
        return supplied

    return PRODUCT_CATEGORIES.get(product, "")


def save_bar_chart(entries, title, output_path):
    """Write a dependency-free SVG horizontal bar chart."""
    width = 920
    row_height = 42
    top = 72
    height = top + max(len(entries), 1) * row_height + 24
    label_x = 170
    bar_x = 190
    max_bar_width = 610
    max_value = max((value for _, value in entries), default=0)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="38" font-family="Arial, sans-serif" font-size="23" '
        f'font-weight="bold" fill="#172554">{escape(title)}</text>',
    ]

    if not entries:
        svg.append(
            '<text x="24" y="100" font-family="Arial, sans-serif" '
            'font-size="15" fill="#475569">No complete data available</text>'
        )
    else:
        for index, (label, value) in enumerate(entries):
            y = top + index * row_height
            bar_width = (value / max_value * max_bar_width) if max_value else 0
            svg.extend([
                f'<text x="{label_x}" y="{y + 19}" text-anchor="end" '
                f'font-family="Arial, sans-serif" font-size="14" '
                f'fill="#334155">{escape(str(label))}</text>',
                f'<rect x="{bar_x}" y="{y}" width="{bar_width:.2f}" height="25" '
                f'rx="4" fill="#2563eb"/>',
                f'<text x="{bar_x + bar_width + 8:.2f}" y="{y + 18}" '
                f'font-family="Arial, sans-serif" font-size="13" '
                f'fill="#0f172a">{value:,.2f}</text>',
            ])

    svg.append("</svg>")
    output_path.write_text("\n".join(svg), encoding="utf-8")


def save_pie_chart(entries, title, output_path):
    """Write a dependency-free SVG pie chart with a value and percentage legend."""
    entries = [(label, value) for label, value in entries if value > 0]
    width = 900
    height = 500
    center_x = 255
    center_y = 270
    radius = 185
    colors = ["#2563eb", "#f97316", "#16a34a", "#9333ea", "#e11d48",
              "#0891b2", "#ca8a04", "#4f46e5"]
    total = sum(value for _, value in entries)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="38" font-family="Arial, sans-serif" font-size="23" '
        f'font-weight="bold" fill="#172554">{escape(title)}</text>',
    ]

    if not entries or total <= 0:
        svg.append(
            '<text x="24" y="90" font-family="Arial, sans-serif" '
            'font-size="15" fill="#475569">No complete data available</text>'
        )
    else:
        start_angle = -pi / 2
        for index, (label, value) in enumerate(entries):
            fraction = value / total
            end_angle = start_angle + fraction * 2 * pi
            color = colors[index % len(colors)]

            if len(entries) == 1:
                middle_angle = start_angle + pi
                middle_x = center_x + radius * cos(middle_angle)
                middle_y = center_y + radius * sin(middle_angle)
                end_x = center_x + radius * cos(start_angle)
                end_y = center_y + radius * sin(start_angle)
                path = (
                    f"M {center_x} {center_y} "
                    f"L {end_x:.2f} {end_y:.2f} "
                    f"A {radius} {radius} 0 1 1 {middle_x:.2f} {middle_y:.2f} "
                    f"A {radius} {radius} 0 1 1 {end_x:.2f} {end_y:.2f} Z"
                )
            else:
                start_x = center_x + radius * cos(start_angle)
                start_y = center_y + radius * sin(start_angle)
                end_x = center_x + radius * cos(end_angle)
                end_y = center_y + radius * sin(end_angle)
                large_arc = 1 if fraction > 0.5 else 0
                path = (
                    f"M {center_x} {center_y} L {start_x:.2f} {start_y:.2f} "
                    f"A {radius} {radius} 0 {large_arc} 1 "
                    f"{end_x:.2f} {end_y:.2f} Z"
                )

            svg.append(
                f'<path d="{path}" fill="{color}" stroke="#ffffff" '
                f'stroke-width="2"><title>{escape(str(label))}: '
                f'£{value:,.2f} ({fraction:.1%})</title></path>'
            )
            start_angle = end_angle

            legend_y = 88 + index * 38
            svg.extend([
                f'<rect x="500" y="{legend_y - 15}" width="18" height="18" '
                f'rx="3" fill="{color}"/>',
                f'<text x="530" y="{legend_y}" font-family="Arial, sans-serif" '
                f'font-size="15" fill="#334155">{escape(str(label))}: '
                f'£{value:,.2f} ({fraction:.1%})</text>',
            ])

        svg.append(
            f'<text x="{center_x}" y="{height - 18}" text-anchor="middle" '
            f'font-family="Arial, sans-serif" font-size="14" fill="#475569">'
            f'Total: £{total:,.2f}</text>'
        )

    svg.append("</svg>")
    output_path.write_text("\n".join(svg), encoding="utf-8")


def save_dashboard(rows, output_path):
    """Create a self-contained HTML dashboard from the cleaned sales rows."""
    data = json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")
    page = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sales Dashboard</title>
  <style>
    :root { color-scheme: light; font-family: Arial, sans-serif; color: #172033; background: #f3f6fb; }
    * { box-sizing: border-box; }
    body { margin: 0; }
    header { padding: 28px max(24px, calc((100% - 1180px) / 2)); color: white; background: #172554; }
    header h1 { margin: 0 0 8px; font-size: 28px; }
    header p { margin: 0; color: #dbeafe; }
    main { max-width: 1180px; margin: 24px auto; padding: 0 20px 36px; }
    .cards, .charts { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
    .card, .panel { padding: 20px; border: 1px solid #e1e7f0; border-radius: 12px; background: white; box-shadow: 0 2px 8px #0f172a0a; }
    .metric { margin-top: 8px; font-size: 27px; font-weight: 700; color: #1d4ed8; }
    .label, .hint { color: #64748b; font-size: 14px; }
    .panel { margin-top: 18px; min-width: 0; }
    .panel h2 { margin: 0 0 8px; font-size: 19px; }
    .chart { width: 100%; height: auto; display: block; overflow: visible; }
    .filter { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 18px 0 10px; }
    select { padding: 9px 12px; border: 1px solid #cbd5e1; border-radius: 7px; background: white; font: inherit; }
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 14px; }
    th, td { padding: 11px 10px; text-align: left; border-bottom: 1px solid #e8edf4; white-space: nowrap; }
    th { color: #475569; background: #f8fafc; }
    .status { color: #a16207; font-weight: 600; }
    .empty { color: #64748b; padding: 20px 0; }
    @media (max-width: 600px) { header { padding: 22px 18px; } main { padding: 0 12px 24px; } .card, .panel { padding: 15px; } }
  </style>
</head>
<body>
  <header>
    <h1>Sales Dashboard</h1>
    <p>Cleaned sales data, summarized by date and category. Incomplete values are not included in revenue totals.</p>
  </header>
  <main>
    <section class="cards" aria-label="Sales summary">
      <div class="card"><div class="label">Revenue from complete sales</div><div class="metric" id="total-revenue"></div></div>
      <div class="card"><div class="label">Sales records</div><div class="metric" id="record-count"></div></div>
      <div class="card"><div class="label">Records needing review</div><div class="metric" id="review-count"></div></div>
    </section>
    <section class="charts" aria-label="Sales charts">
      <div class="panel"><h2>Revenue by date</h2><p class="hint">Only complete sales contribute to revenue; dates with incomplete orders are still shown.</p><div id="date-chart"></div></div>
      <div class="panel"><h2>Revenue by region</h2><div id="region-chart"></div></div>
      <div class="panel"><h2>Revenue share by product</h2><div id="product-chart"></div></div>
    </section>
    <section class="panel">
      <h2>Sales records by date</h2>
      <div class="filter">
        <label for="date-filter">Show date:</label>
        <select id="date-filter"><option value="all">All dates</option></select>
        <span class="hint" id="visible-count"></span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Date</th><th>Order</th><th>Region</th><th>Salesperson</th><th>Product</th><th>Qty</th><th>Total</th><th>Status</th></tr></thead>
          <tbody id="sales-rows"></tbody>
        </table>
      </div>
    </section>
  </main>
  <script>
    const sales = __SALES_DATA__;
    const palette = ["#2563eb", "#f97316", "#16a34a", "#9333ea", "#e11d48", "#0891b2", "#ca8a04"];
    const currency = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP" });
    const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[char]);
    const complete = sales.filter(row => typeof row.Total_Sales === "number");
    const sum = rows => rows.reduce((total, row) => total + row.Total_Sales, 0);
    document.getElementById("total-revenue").textContent = currency.format(sum(complete));
    document.getElementById("record-count").textContent = sales.length;
    document.getElementById("review-count").textContent = sales.filter(row =>
      !row.Date || !row.Order_ID || !row.Region || !row.Salesperson ||
      !row.Product || row.Total_Sales === null
    ).length;

    function renderLineChart(container, entries) {
      const width = 760, height = 300, left = 58, right = 18, top = 18, bottom = 55;
      if (!entries.length) {
        container.innerHTML = '<p class="empty">No dated sales available.</p>';
        return;
      }
      const max = Math.max(...entries.map(item => item.value), 1);
      const x = index => left + (entries.length === 1 ? (width - left - right) / 2 :
        index * (width - left - right) / (entries.length - 1));
      const y = value => height - bottom - value / max * (height - top - bottom);
      let svg = `<svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Daily revenue line chart">`;
      for (let tick = 0; tick <= 4; tick++) {
        const value = max * tick / 4, tickY = y(value);
        svg += `<line x1="${left}" y1="${tickY}" x2="${width - right}" y2="${tickY}" stroke="#e2e8f0"/>`;
        svg += `<text x="${left - 8}" y="${tickY + 4}" text-anchor="end" font-size="11" fill="#64748b">${currency.format(value)}</text>`;
      }
      const points = entries.map((item, index) => `${x(index)},${y(item.value)}`).join(" ");
      svg += `<polyline points="${points}" fill="none" stroke="#2563eb" stroke-width="3" stroke-linejoin="round"/>`;
      entries.forEach((item, index) => {
        const px = x(index), py = y(item.value);
        svg += `<circle cx="${px}" cy="${py}" r="5" fill="#2563eb"><title>${esc(item.date)}: ${currency.format(item.value)} (${item.orders} orders)</title></circle>`;
        svg += `<text x="${px}" y="${height - bottom + 20}" text-anchor="middle" font-size="11" fill="#475569">${esc(item.date.slice(5))}</text>`;
      });
      svg += "</svg>";
      container.innerHTML = svg;
    }

    function renderBars(container, entries, title) {
      const width = 700, rowHeight = 38, height = Math.max(100, 54 + entries.length * rowHeight);
      if (!entries.length) {
        container.innerHTML = '<p class="empty">No complete sales available.</p>';
        return;
      }
      const left = 145, maxWidth = 390, max = Math.max(...entries.map(item => item.value), 1);
      let svg = `<svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(title)}">`;
      entries.forEach((item, index) => {
        const y = 28 + index * rowHeight, barWidth = item.value / max * maxWidth;
        svg += `<text x="${left - 10}" y="${y + 17}" text-anchor="end" font-size="13" fill="#334155">${esc(item.label)}</text>`;
        svg += `<rect x="${left}" y="${y}" width="${barWidth}" height="23" rx="4" fill="${palette[index % palette.length]}"/>`;
        svg += `<text x="${left + barWidth + 7}" y="${y + 16}" font-size="12" fill="#334155">${currency.format(item.value)}</text>`;
      });
      svg += "</svg>";
      container.innerHTML = svg;
    }

    function renderPie(container, entries) {
      const width = 700, height = 330, cx = 155, cy = 165, radius = 125;
      if (!entries.length) {
        container.innerHTML = '<p class="empty">No complete sales available.</p>';
        return;
      }
      const total = entries.reduce((value, item) => value + item.value, 0);
      let angle = -Math.PI / 2;
      let svg = `<svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Revenue share by product pie chart">`;
      entries.forEach((item, index) => {
        const fraction = item.value / total, end = angle + fraction * Math.PI * 2;
        const sx = cx + radius * Math.cos(angle), sy = cy + radius * Math.sin(angle);
        const ex = cx + radius * Math.cos(end), ey = cy + radius * Math.sin(end);
        const large = fraction > 0.5 ? 1 : 0;
        const path = entries.length === 1
          ? `M ${cx} ${cy} L ${cx + radius} ${cy} A ${radius} ${radius} 0 1 1 ${cx - radius} ${cy} A ${radius} ${radius} 0 1 1 ${cx + radius} ${cy} Z`
          : `M ${cx} ${cy} L ${sx} ${sy} A ${radius} ${radius} 0 ${large} 1 ${ex} ${ey} Z`;
        const color = palette[index % palette.length];
        svg += `<path d="${path}" fill="${color}" stroke="white" stroke-width="2"><title>${esc(item.label)}: ${currency.format(item.value)} (${(fraction * 100).toFixed(1)}%)</title></path>`;
        const ly = 58 + index * 36;
        svg += `<rect x="330" y="${ly - 14}" width="16" height="16" rx="3" fill="${color}"/>`;
        svg += `<text x="355" y="${ly}" font-size="13" fill="#334155">${esc(item.label)} — ${currency.format(item.value)} (${(fraction * 100).toFixed(1)}%)</text>`;
        angle = end;
      });
      svg += "</svg>";
      container.innerHTML = svg;
    }

    const dailyMap = new Map();
    sales.forEach(row => {
      if (!row.Date) return;
      if (!dailyMap.has(row.Date)) dailyMap.set(row.Date, { date: row.Date, value: 0, orders: 0 });
      const item = dailyMap.get(row.Date);
      item.orders++;
      if (typeof row.Total_Sales === "number") item.value += row.Total_Sales;
    });
    renderLineChart(document.getElementById("date-chart"),
      [...dailyMap.values()].sort((a, b) => a.date.localeCompare(b.date)));

    const groupRevenue = key => {
      const groups = new Map();
      complete.forEach(row => {
        const label = row[key] || "Unspecified";
        groups.set(label, (groups.get(label) || 0) + row.Total_Sales);
      });
      return [...groups].map(([label, value]) => ({ label, value }))
        .sort((a, b) => b.value - a.value);
    };
    renderBars(document.getElementById("region-chart"), groupRevenue("Region"), "Revenue by region");
    renderPie(document.getElementById("product-chart"), groupRevenue("Product"));

    const dates = [...new Set(sales.map(row => row.Date || ""))].sort((a, b) =>
      a && b ? a.localeCompare(b) : a ? -1 : b ? 1 : 0);
    const filter = document.getElementById("date-filter");
    dates.forEach(date => {
      const option = document.createElement("option");
      option.value = date || "undated";
      option.textContent = date || "Undated";
      filter.appendChild(option);
    });
    function renderTable() {
      const selected = filter.value;
      const visible = sales.filter(row => selected === "all" ||
        (selected === "undated" ? !row.Date : row.Date === selected))
        .sort((a, b) => (a.Date || "9999").localeCompare(b.Date || "9999") ||
          (a.Order_ID || "").localeCompare(b.Order_ID || ""));
      document.getElementById("visible-count").textContent = `${visible.length} record(s)`;
      document.getElementById("sales-rows").innerHTML = visible.map(row => {
        const needsReview = !row.Date || !row.Order_ID || !row.Region ||
          !row.Salesperson || !row.Product || row.Total_Sales === null;
        return `<tr>
          <td>${esc(row.Date || "Undated")}</td><td>${esc(row.Order_ID || "—")}</td>
          <td>${esc(row.Region || "—")}</td><td>${esc(row.Salesperson || "—")}</td>
          <td>${esc(row.Product || "—")}</td><td>${row.Quantity ?? "—"}</td>
          <td>${row.Total_Sales === null ? "—" : currency.format(row.Total_Sales)}</td>
          <td class="${needsReview ? "status" : ""}">${needsReview ? "Needs review" : "Complete"}</td>
        </tr>`;
      }).join("");
    }
    filter.addEventListener("change", renderTable);
    renderTable();
  </script>
</body>
</html>
"""
    page = page.replace("__SALES_DATA__", data)
    output_path.write_text(page, encoding="utf-8")


raw_rows = []
# Read the source CSV into memory for cleaning and analysis.
with SOURCE.open("r", newline="", encoding="utf-8-sig") as source:
    raw_rows = list(csv.DictReader(source))

# Infer two values that can be established from the surrounding order sequence.
inferred_fields = defaultdict(list)
known_order_ids = {
    clean_text(row["Order_ID"]).upper()
    for row in raw_rows
    if clean_text(row["Order_ID"])
}
if INFERRED_ORDER_ID not in known_order_ids:
    for row in raw_rows:
        if (not clean_text(row["Order_ID"])
                and normalize_date(row["Date"]) == INFERRED_ORDER_DATE):
            row["Order_ID"] = INFERRED_ORDER_ID
            inferred_fields["Order_ID"].append(INFERRED_ORDER_ID)

clean_rows = []
seen_order_ids = set()
missing_fields = defaultdict(list)

# Process each row, remove duplicates, normalize values, and calculate totals.
for index, raw in enumerate(raw_rows, start=1):
    order_id = clean_text(raw["Order_ID"]).upper()

    # Remove repeated order IDs because they represent duplicate sales rows.
    if order_id and order_id in seen_order_ids:
        missing_fields["duplicate Order_ID"].append(order_id)
        continue
    if order_id:
        seen_order_ids.add(order_id)

    date = normalize_date(raw["Date"])
    if not date and index > 1:
        previous_date = normalize_date(raw_rows[index - 2]["Date"])
        next_date = normalize_date(raw_rows[index]["Date"]) if index < len(raw_rows) else ""
        if previous_date and (not next_date or previous_date == next_date):
            date = previous_date
            inferred_fields["Date"].append(f"row {index}: {date}")

    region = title_case(raw["Region"])
    salesperson = title_case(raw["Salesperson"])
    product = title_case(raw["Product"])
    category = infer_category(product, raw["Category"])
    quantity = normalize_quantity(raw["Quantity"])
    unit_price = normalize_price(raw["Unit_Price"])

    # Record number words that were inferred from text.
    quantity_text = clean_text(raw["Quantity"]).lower()
    if quantity_text and quantity_text not in NUMERIC_QUANTITY_TEXT \
            and quantity is not None:
        inferred_fields["Quantity"].append(
            f"{order_id or f'row {index}'}: {quantity}"
        )

    if not clean_text(raw["Region"]):
        missing_fields["Region"].append(order_id or f"row {index}")
    if not salesperson:
        missing_fields["Salesperson"].append(order_id or f"row {index}")
    if not product:
        missing_fields["Product"].append(order_id or f"row {index}")
    if not date:
        missing_fields["Date"].append(order_id or f"row {index}")
    if not order_id:
        missing_fields["Order_ID"].append(f"row {index}")
    if quantity is None:
        missing_fields["Quantity"].append(order_id or f"row {index}")
    if unit_price is None:
        missing_fields["Unit_Price"].append(order_id or f"row {index}")

    # Infer the category only when the product uniquely determines it.
    if not clean_text(raw["Category"]) and category:
        inferred_fields["Category"].append(
            f"{order_id or f'row {index}'}: {category}"
        )

    total_sales = None
    if quantity is not None and unit_price is not None:
        total_sales = round(quantity * unit_price, 2)

    clean_rows.append({
        "Date": date,
        "Order_ID": order_id,
        "Region": region,
        "Salesperson": salesperson,
        "Product": product,
        "Category": category,
        "Quantity": quantity,
        "Unit_Price": unit_price,
        "Total_Sales": total_sales,
    })

# Define the cleaned CSV columns for the final export.
fieldnames = CLEANED_FIELDNAMES

# Totals include only rows with a region, quantity, and unit price.
totals = defaultdict(float)
count_by_region = defaultdict(int)
excluded_by_region = defaultdict(int)
for row in clean_rows:
    region = row["Region"]
    if not region:
        continue
    if row["Quantity"] is not None and row["Unit_Price"] is not None:
        totals[region] += row["Total_Sales"]
        count_by_region[region] += 1
    else:
        excluded_by_region[region] += 1

# Summarize revenue by product and date for additional analysis and charts.
revenue_by_product = defaultdict(float)
revenue_by_date = defaultdict(float)
revenue_by_category = defaultdict(float)
units_by_product = defaultdict(int)
complete_sales = [row for row in clean_rows if row["Total_Sales"] is not None]
for row in complete_sales:
    if row["Product"]:
        revenue_by_product[row["Product"]] += row["Total_Sales"]
        if row["Quantity"] is not None:
            units_by_product[row["Product"]] += row["Quantity"]
    if row["Date"]:
        revenue_by_date[row["Date"]] += row["Total_Sales"]
    if row["Category"]:
        revenue_by_category[row["Category"]] += row["Total_Sales"]

# Generate three SVG charts without requiring external plotting packages.
CHART_OUTPUT.mkdir(parents=True, exist_ok=True)
save_bar_chart(
    sorted(totals.items(), key=lambda item: item[1], reverse=True),
    CHARTS["revenue_by_region"]["title"],
    CHART_OUTPUT / CHARTS["revenue_by_region"]["filename"],
)
save_bar_chart(
    sorted(revenue_by_product.items(), key=lambda item: item[1], reverse=True),
    CHARTS["revenue_by_product"]["title"],
    CHART_OUTPUT / CHARTS["revenue_by_product"]["filename"],
)
save_bar_chart(
    sorted(revenue_by_date.items()),
    CHARTS["daily_revenue"]["title"],
    CHART_OUTPUT / CHARTS["daily_revenue"]["filename"],
)
save_pie_chart(
    sorted(totals.items(), key=lambda item: item[1], reverse=True),
    CHARTS["pie_revenue_by_region"]["title"],
    CHART_OUTPUT / CHARTS["pie_revenue_by_region"]["filename"],
)
save_pie_chart(
    sorted(revenue_by_category.items(), key=lambda item: item[1], reverse=True),
    CHARTS["pie_revenue_by_category"]["title"],
    CHART_OUTPUT / CHARTS["pie_revenue_by_category"]["filename"],
)
save_pie_chart(
    sorted(revenue_by_product.items(), key=lambda item: item[1], reverse=True),
    CHARTS["pie_revenue_by_product"]["title"],
    CHART_OUTPUT / CHARTS["pie_revenue_by_product"]["filename"],
)
save_dashboard(clean_rows, DASHBOARD_OUTPUT)

print(f"Charts saved in: {CHART_OUTPUT}")
print(f"HTML dashboard saved to: {DASHBOARD_OUTPUT}")
print(f"Rows retained: {len(clean_rows)}")
print(f"Duplicate rows removed: {len(raw_rows) - len(clean_rows)}")
print(f"Complete sales analyzed: {len(complete_sales)}")
print(f"Total revenue from complete sales: £{sum(row['Total_Sales'] for row in complete_sales):,.2f}")
print(f"Units sold with known quantities: {sum(units_by_product.values())}")
if revenue_by_product:
    top_product = max(revenue_by_product.items(), key=lambda item: item[1])
    print(f"Top product by revenue: {top_product[0]} (£{top_product[1]:,.2f})")
if revenue_by_date:
    top_day = max(revenue_by_date.items(), key=lambda item: item[1])
    print(f"Highest-revenue date: {top_day[0]} (£{top_day[1]:,.2f})")
print("\nTotals by region:")
if totals:
    for region in sorted(totals):
        print(
            f"{region}: £{totals[region]:,.2f} "
            f"({count_by_region[region]} complete sales)"
        )
else:
    print("No complete sales rows available.")

print("\nRows excluded from totals because required values are missing:")
for region in sorted(excluded_by_region):
    print(f"{region}: {excluded_by_region[region]}")

if inferred_fields:
    print("\nValues inferred:")
    for field in sorted(inferred_fields):
        print(f"{field}: {', '.join(inferred_fields[field])}")
else:
    print("\nValues inferred: none")

if missing_fields:
    print("\nMissing or uncertain values left blank:")
    for field in sorted(missing_fields):
        print(f"{field}: {', '.join(sorted(set(missing_fields[field])))}")
else:
    print("\nMissing or uncertain values left blank: none")

# Export the cleaned data after the analysis and summary are complete.
CLEAN_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
with CLEAN_OUTPUT.open("w", newline="", encoding="utf-8") as destination:
    writer = csv.DictWriter(destination, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(clean_rows)

print(f"\nCleaned data exported to: {CLEAN_OUTPUT}")
