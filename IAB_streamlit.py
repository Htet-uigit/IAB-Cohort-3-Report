from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------
# Page Configuration & IAB Brand Palette
# ---------------------------------------------------------
st.set_page_config(
    page_title="IAB Cohort 3 Tier 1 Data Report",
    layout="wide",
)

IAB_NAVY = "#002A72"
IAB_RED = "#F7060A"
IAB_LIGHT_GRAY = "#F4F4F4"

st.markdown(
    f"""
    <style>
        .stApp {{
            background-color: {IAB_LIGHT_GRAY};
            color: {IAB_NAVY};
        }}
        [data-testid="stSidebar"] {{
            background-color: #FFFFFF;
            border-right: 1px solid #E2E6EE;
        }}
        .sidebar-title {{
            color: {IAB_NAVY};
            font-size: 1.45rem;
            font-weight: 800;
            line-height: 1.25;
            margin-top: 0.75rem;
            margin-bottom: 0.35rem;
        }}
        .sidebar-subtitle {{
            color: {IAB_NAVY};
            opacity: 0.8;
            font-size: 0.92rem;
            margin-bottom: 1.2rem;
        }}
        .slogan-banner {{
            background: linear-gradient(120deg, {IAB_NAVY} 0%, #001B4D 100%);
            border-radius: 12px;
            padding: 18px 24px;
            margin-bottom: 1.25rem;
            border-left: 6px solid {IAB_RED};
            box-shadow: 0 2px 8px rgba(0, 42, 114, 0.08);
        }}
        .slogan-myanmar {{
            color: #FFFFFF;
            font-size: 1.15rem;
            font-weight: 600;
            margin-bottom: 0.25rem;
        }}
        .slogan-english {{
            color: #FFFFFF;
            font-size: 1.4rem;
            font-weight: 800;
            letter-spacing: 0.3px;
            margin: 0;
        }}
        .slogan-build {{
            color: {IAB_RED};
        }}
        .section-title {{
            color: {IAB_NAVY};
            font-size: 1.2rem;
            font-weight: 700;
            margin-top: 0.4rem;
            margin-bottom: 0.4rem;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# Data Loading & Cleaning
# ---------------------------------------------------------
@st.cache_data
def load_and_clean_data(csv_path: str = "IAB cohort 3 registration.csv") -> pd.DataFrame:
    df = pd.read_csv(csv_path)

    location_column = next(
        (col for col in df.columns if str(col).startswith("Where are you currently based")),
        None,
    )
    if location_column is None:
        raise KeyError("Could not find the currently-based city/town column.")

    region_column = "State/Region/Country"
    if region_column not in df.columns:
        location_position = df.columns.get_loc(location_column)
        region_source = next(
            (
                col
                for col in df.columns[location_position + 1 :]
                if str(col).startswith("Unnamed:") and df[col].notna().any()
            ),
            None,
        )
        if region_source is not None:
            df.rename(columns={region_source: region_column}, inplace=True)
        else:
            df.insert(location_position + 1, region_column, "Unknown")

    empty_spacers = [
        col for col in df.columns if str(col).startswith("Unnamed:") and df[col].isna().all()
    ]
    df.drop(columns=empty_spacers, inplace=True)

    country_aliases = {
        "burma": "Myanmar",
        "myanmar (burma)": "Myanmar",
    }
    country_only_values = {
        "myanmar",
        "thailand",
        "india",
        "indonesia",
        "bangladesh",
    }

    def extract_country(value):
        if pd.isna(value) or not str(value).strip():
            return "Myanmar"
        text = " ".join(str(value).strip().split())
        if text.casefold() in country_only_values:
            return country_aliases.get(text.casefold(), text.title())
        if "," in text:
            _, country = (part.strip() for part in text.rsplit(",", 1))
            return country_aliases.get(country.casefold(), country.title())
        return "Myanmar"

    df["Cleaned_Country"] = df[location_column].map(extract_country)
    return df


def strip_burmese_and_parens(value) -> str:
    label = str(value).split("(", 1)[0]
    label = "".join(ch for ch in label if not (0x1000 <= ord(ch) <= 0x109F))
    cleaned = " ".join(label.split()).strip()
    if cleaned.casefold() == "prefer not to say":
        return "Prefer not to say"
    return cleaned


def split_top_level_commas(text: str) -> list[str]:
    parts = []
    depth = 0
    start = 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    parts.append(text[start:].strip())
    return [p for p in parts if p]


# ---------------------------------------------------------
# Visualization Builders
# ---------------------------------------------------------
def build_age_chart(df: pd.DataFrame):
    age_col = next((col for col in df.columns if str(col).startswith("Age Range")), None)
    if age_col is None:
        raise KeyError("Could not find the 'Age Range' column.")

    age_values = df[age_col].fillna("Missing").astype(str).str.strip().replace("", "Missing")
    age_values = age_values.str.replace(r"\s*\([^)]*\)", "", regex=True).str.strip()
    age_counts = age_values.value_counts()

    age_order = ["under 18", "18 - 24", "25 - 30", "31 - 35", "36 or above"]

    def age_rank(val):
        for idx, prefix in enumerate(age_order):
            if val.casefold().startswith(prefix):
                return idx
        return len(age_order)

    age_counts = age_counts.reindex(sorted(age_counts.index, key=age_rank))
    summary = age_counts.rename("Participants").to_frame()
    summary["Percent"] = (summary["Participants"] / len(df) * 100).round(1)
    summary.index = summary.index.map(strip_burmese_and_parens)

    largest = summary["Participants"].max()
    colors = [IAB_RED if c == largest else IAB_NAVY for c in summary["Participants"]]

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    fig.patch.set_facecolor(IAB_LIGHT_GRAY)
    ax.set_facecolor(IAB_LIGHT_GRAY)

    bars = ax.bar(summary.index, summary["Participants"], color=colors, width=0.65, zorder=3)
    for bar, count, pct, color in zip(bars, summary["Participants"], summary["Percent"], colors):
        ax.annotate(
            f"{count} ({pct:.1f}%)",
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 6),
            textcoords="offset points",
            ha="center",
            va="bottom",
            color=color,
            fontsize=9,
            fontweight="bold",
        )

    ax.set_title(
        "Participants by Age Range",
        loc="left",
        color=IAB_NAVY,
        fontsize=15,
        fontweight="bold",
        pad=20,
    )
    ax.set_xlabel("Age range", color=IAB_NAVY, labelpad=8)
    ax.set_ylabel("Participants", color=IAB_NAVY, labelpad=8)
    ax.set_ylim(0, largest * 1.22)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=IAB_NAVY, alpha=0.14, linewidth=0.8)
    ax.tick_params(axis="x", colors=IAB_NAVY, labelsize=9.5, length=0, pad=6)
    ax.tick_params(axis="y", colors=IAB_NAVY, labelsize=9, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    fig.tight_layout(pad=1.6)
    return fig


def build_gender_chart(df: pd.DataFrame):
    gender_col = next((col for col in df.columns if str(col).startswith("Gender")), None)
    if gender_col is None:
        raise KeyError("Could not find the 'Gender' column.")

    gender_values = df[gender_col].fillna("Missing").astype(str).str.strip().replace("", "Missing")
    gender_values = gender_values.map(strip_burmese_and_parens)
    gender_counts = gender_values.value_counts()

    summary = gender_counts.rename("Participants").to_frame()
    summary["Percent"] = (summary["Participants"] / summary["Participants"].sum() * 100).round(1)

    palette = [IAB_RED, IAB_NAVY, "#7A8BA8", "#AEB8C7", "#D5D9E0"]
    colors = [palette[i % len(palette)] for i in range(len(summary))]

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    fig.patch.set_facecolor(IAB_LIGHT_GRAY)
    ax.set_facecolor(IAB_LIGHT_GRAY)

    wedges, _, _ = ax.pie(
        summary["Participants"],
        colors=colors,
        startangle=90,
        counterclock=False,
        autopct=lambda pct: f"{pct:.1f}%" if pct >= 4 else "",
        pctdistance=0.68,
        wedgeprops={"edgecolor": IAB_LIGHT_GRAY, "linewidth": 2},
        textprops={"color": "white", "fontsize": 9.5, "fontweight": "bold"},
    )

    legend_labels = [
        f"{label} — {count} ({pct:.1f}%)"
        for label, count, pct in zip(summary.index, summary["Participants"], summary["Percent"])
    ]
    ax.legend(
        wedges,
        legend_labels,
        title="Gender",
        loc="center left",
        bbox_to_anchor=(1.0, 0.5),
        frameon=False,
        labelcolor=IAB_NAVY,
        title_fontsize=9.5,
        fontsize=8.5,
    )

    ax.set_title(
        "Participants by Gender",
        loc="left",
        color=IAB_NAVY,
        fontsize=15,
        fontweight="bold",
        pad=16,
    )
    ax.axis("equal")
    fig.tight_layout(pad=1.4)
    return fig


def build_country_map(df: pd.DataFrame):
    country_df = (
        df["Cleaned_Country"]
        .value_counts()
        .rename_axis("Country")
        .reset_index(name="Participants")
    )

    country_label_coords = {
        "Myanmar": (19.5, 96.3),
        "Thailand": (15.5, 101.0),
        "Bangladesh": (23.7, 90.4),
        "India": (21.5, 79.0),
        "Indonesia": (-7.2, 110.5),
        "Vietnam": (14.5, 108.2),
    }

    country_df["lat"] = country_df["Country"].map(
        lambda c: country_label_coords.get(c, (18.0, 96.0))[0]
    )
    country_df["lon"] = country_df["Country"].map(
        lambda c: country_label_coords.get(c, (18.0, 96.0))[1]
    )
    country_df["label"] = country_df["Participants"].astype(str)

    fig = px.choropleth(
        country_df,
        locations="Country",
        locationmode="country names",
        color="Participants",
        scope="asia",
        color_continuous_scale=[[0.0, IAB_NAVY], [1.0, IAB_NAVY]],
        hover_name="Country",
        hover_data={
            "Participants": True,
            "Country": False,
            "lat": False,
            "lon": False,
            "label": False,
        },
        title="Participants by Country",
    )

    fig.add_trace(
        go.Scattergeo(
            lat=country_df["lat"],
            lon=country_df["lon"],
            text=country_df["label"],
            mode="text",
            textfont=dict(color=IAB_RED, size=13, family="Arial"),
            hoverinfo="skip",
            showlegend=False,
        )
    )

    fig.update_coloraxes(showscale=False)
    fig.update_geos(
        showland=False,
        showocean=False,
        showcountries=True,
        countrycolor="#FFFFFF",
        countrywidth=1.0,
        showcoastlines=False,
        showframe=False,
        lonaxis_range=[70, 128],
        lataxis_range=[-11, 31],
    )
    fig.update_layout(
        paper_bgcolor=IAB_LIGHT_GRAY,
        plot_bgcolor=IAB_LIGHT_GRAY,
        font={"color": IAB_NAVY},
        title={"font": {"size": 16, "color": IAB_NAVY}, "x": 0.02},
        height=430,
        margin={"l": 10, "r": 10, "t": 44, "b": 10},
    )
    return fig


def build_org_affiliation_chart(df: pd.DataFrame):
    org_col = next(
        (col for col in df.columns if "community group, school, CSO or organization" in str(col)),
        None,
    )
    if org_col is None:
        raise KeyError("Could not find the organization affiliation column.")

    counts = df[org_col].fillna("Missing").astype(str).str.strip().value_counts()
    largest = counts.max()
    colors = [IAB_RED if v == largest else IAB_NAVY for v in counts.values]

    fig, ax = plt.subplots(figsize=(8.0, 4.4))
    fig.patch.set_facecolor(IAB_LIGHT_GRAY)
    ax.set_facecolor(IAB_LIGHT_GRAY)

    bars = ax.bar(counts.index, counts.values, color=colors, width=0.5, zorder=3)
    for bar, count, color in zip(bars, counts.values, colors):
        pct = count / len(df) * 100
        ax.annotate(
            f"{count} ({pct:.1f}%)",
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 6),
            textcoords="offset points",
            ha="center",
            va="bottom",
            color=color,
            fontsize=9.5,
            fontweight="bold",
        )

    ax.set_title(
        "Part of a Group, School, CSO, or Org",
        loc="left",
        color=IAB_NAVY,
        fontsize=14.5,
        fontweight="bold",
        pad=18,
    )
    ax.set_ylabel("Participants", color=IAB_NAVY, labelpad=8)
    ax.set_ylim(0, largest * 1.22)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=IAB_NAVY, alpha=0.14, linewidth=0.8)
    ax.tick_params(axis="x", colors=IAB_NAVY, labelsize=10, length=0, pad=6)
    ax.tick_params(axis="y", colors=IAB_NAVY, labelsize=9, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    fig.tight_layout(pad=1.5)
    return fig


def build_activities_chart(df: pd.DataFrame):
    act_col = next(
        (col for col in df.columns if str(col).startswith("What are you mainly doing right now")),
        None,
    )
    if act_col is None:
        raise KeyError("Could not find the current activity column.")

    activity_map = {
        "studying": "Studying",
        "volunteering": "Volunteering / Community work",
        "employed full-time": "Employed full-time",
        "employed part-time": "Employed part-time",
        "looking for jobs": "Looking for jobs",
        "self- employed": "Self-employed",
        "self-employed": "Self-employed",
    }

    counts = {}
    for val in df[act_col].dropna():
        for part in split_top_level_commas(str(val)):
            low = part.lower()
            matched = next(
                (label for prefix, label in activity_map.items() if low.startswith(prefix)),
                "Other",
            )
            counts[matched] = counts.get(matched, 0) + 1

    series = pd.Series(counts).sort_values(ascending=True)
    largest = series.max()
    colors = [IAB_RED if v == largest else IAB_NAVY for v in series.values]

    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    fig.patch.set_facecolor(IAB_LIGHT_GRAY)
    ax.set_facecolor(IAB_LIGHT_GRAY)

    bars = ax.barh(series.index, series.values, color=colors, height=0.62, zorder=3)
    for bar, count, color in zip(bars, series.values, colors):
        ax.annotate(
            f"{count}",
            (bar.get_width(), bar.get_y() + bar.get_height() / 2),
            xytext=(6, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            color=color,
            fontsize=9.5,
            fontweight="bold",
        )

    ax.set_title(
        "Current Activities & Roles",
        loc="left",
        color=IAB_NAVY,
        fontsize=14.5,
        fontweight="bold",
        pad=18,
    )
    ax.set_xlabel("Mentions across participants", color=IAB_NAVY, labelpad=8)
    ax.set_xlim(0, largest * 1.16)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=IAB_NAVY, alpha=0.14, linewidth=0.8)
    ax.tick_params(axis="x", colors=IAB_NAVY, labelsize=9, length=0, pad=6)
    ax.tick_params(axis="y", colors=IAB_NAVY, labelsize=9.5, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    fig.tight_layout(pad=1.5)
    return fig


def build_focus_fields_chart(df: pd.DataFrame):
    issues_col = next(
        (col for col in df.columns if str(col).startswith("Which issues matter most to you")),
        None,
    )
    if issues_col is None:
        raise KeyError("Could not find the focus issues column.")

    counts = {}
    for val in df[issues_col].dropna():
        for part in split_top_level_commas(str(val)):
            field_name = part.split("/", 1)[0].strip()
            if field_name:
                counts[field_name] = counts.get(field_name, 0) + 1

    series = pd.Series(counts).sort_values(ascending=True)
    largest = series.max()
    colors = [IAB_RED if v == largest else IAB_NAVY for v in series.values]

    fig, ax = plt.subplots(figsize=(11.0, 4.6))
    fig.patch.set_facecolor(IAB_LIGHT_GRAY)
    ax.set_facecolor(IAB_LIGHT_GRAY)

    bars = ax.barh(series.index, series.values, color=colors, height=0.62, zorder=3)
    for bar, count, color in zip(bars, series.values, colors):
        ax.annotate(
            f"{count}",
            (bar.get_width(), bar.get_y() + bar.get_height() / 2),
            xytext=(6, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            color=color,
            fontsize=9.5,
            fontweight="bold",
        )

    ax.set_title(
        "Key Social & Community Focus Areas",
        loc="left",
        color=IAB_NAVY,
        fontsize=15,
        fontweight="bold",
        pad=18,
    )
    ax.set_xlabel("Selections (up to 3 per participant)", color=IAB_NAVY, labelpad=8)
    ax.set_xlim(0, largest * 1.15)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=IAB_NAVY, alpha=0.14, linewidth=0.8)
    ax.tick_params(axis="x", colors=IAB_NAVY, labelsize=9, length=0, pad=6)
    ax.tick_params(axis="y", colors=IAB_NAVY, labelsize=9.5, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    fig.tight_layout(pad=1.6)
    return fig


# ---------------------------------------------------------
# Sidebar: Main Logo + Report Title + Summary
# ---------------------------------------------------------
data = load_and_clean_data("IAB cohort 3 registration.csv")

with st.sidebar:
    logo_path = Path("main logo.jpg")
    if logo_path.exists():
        st.image(str(logo_path), use_container_width=True)
    else:
        st.markdown(
            f"""
            <div style="
                background-color:{IAB_NAVY};
                color:#FFFFFF;
                padding:14px 16px;
                border-radius:8px;
                font-weight:800;
                font-size:1.15rem;
                letter-spacing:0.5px;
            ">
                IAB
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="sidebar-title">IAB Cohort 3 Tier 1 Data Report</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sidebar-subtitle">Participant demographics, geography, affiliations & focus fields</div>',
        unsafe_allow_html=True,
    )

    org_col = next(
        (col for col in data.columns if "community group, school, CSO or organization" in str(col)),
        None,
    )
    org_yes_count = (
        int((data[org_col].astype(str).str.strip() == "Yes").sum()) if org_col else 0
    )

    st.metric("Total Participants", len(data))
    st.metric("Countries Represented", data["Cleaned_Country"].nunique())
    st.metric("In Group / School / CSO / Org", org_yes_count)


# ---------------------------------------------------------
# Main Panel: Slogan Banner + Visualizations on the Right
# ---------------------------------------------------------
slogan_path = Path("slogan.jpg")
if slogan_path.exists():
    st.image(str(slogan_path), use_container_width=True)
else:
    st.markdown(
        f"""
        <div class="slogan-banner">
            <div class="slogan-myanmar">ကိုယ်ထူကိုယ်ထပြောင်းလဲမှုများဆီသို့</div>
            <p class="slogan-english">Explore. <span class="slogan-build">Build.</span> Impact.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

# Row 1: Age & Gender
row1_col1, row1_col2 = st.columns(2)
with row1_col1:
    st.markdown('<div class="section-title">Age Range</div>', unsafe_allow_html=True)
    age_fig = build_age_chart(data)
    st.pyplot(age_fig, use_container_width=True)
    plt.close(age_fig)

with row1_col2:
    st.markdown('<div class="section-title">Gender</div>', unsafe_allow_html=True)
    gender_fig = build_gender_chart(data)
    st.pyplot(gender_fig, use_container_width=True)
    plt.close(gender_fig)

# Row 2: Country Map + Country Count List Beside It
st.markdown('<div class="section-title">Geographic Distribution by Country</div>', unsafe_allow_html=True)
map_col, list_col = st.columns([2.3, 1])

with map_col:
    country_map_fig = build_country_map(data)
    st.plotly_chart(country_map_fig, use_container_width=True)

with list_col:
    country_list_series = data["Cleaned_Country"].value_counts()
    st.markdown(
        f"""
        <div style="
            background-color: #FFFFFF;
            border-radius: 10px;
            padding: 18px 20px;
            border: 1px solid #E2E6EE;
            margin-top: 8px;
        ">
            <div style="
                color: {IAB_NAVY};
                font-size: 1.05rem;
                font-weight: 700;
                margin-bottom: 12px;
            ">
                Countries & Counts
            </div>
        """,
        unsafe_allow_html=True,
    )
    for country_name, count in country_list_series.items():
        st.markdown(
            f"""
            <div style="
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 7px 0;
                border-bottom: 1px solid #F0F2F6;
                color: {IAB_NAVY};
                font-size: 0.96rem;
                font-weight: 600;
            ">
                <span>{country_name}</span>
                <span style="color: {IAB_RED}; font-weight: 700;">({count})</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

# Row 3: Organization Affiliation & Current Activities
row3_col1, row3_col2 = st.columns([1, 1.3])
with row3_col1:
    st.markdown('<div class="section-title">Organization / Group Affiliation</div>', unsafe_allow_html=True)
    org_fig = build_org_affiliation_chart(data)
    st.pyplot(org_fig, use_container_width=True)
    plt.close(org_fig)

with row3_col2:
    st.markdown('<div class="section-title">Current Activities & Roles</div>', unsafe_allow_html=True)
    act_fig = build_activities_chart(data)
    st.pyplot(act_fig, use_container_width=True)
    plt.close(act_fig)

# Row 4: Focus Fields / Issues
st.markdown('<div class="section-title">Focus Fields & Issues</div>', unsafe_allow_html=True)
focus_fig = build_focus_fields_chart(data)
st.pyplot(focus_fig, use_container_width=True)
plt.close(focus_fig)