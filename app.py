from __future__ import annotations

from datetime import date, datetime
from io import StringIO
from pathlib import Path

import pandas as pd
import streamlit as st


APP_TITLE = "투석환자 일정 체크 도우미"

FIELDS = {
    "patient_code": "환자 식별 정보",
    "ward": "병동/구분",
    "lab_date": "혈액검사일",
    "prescription_check_date": "처방 확인일",
    "result_visit_date": "결과 진료일",
    "notes": "특이사항",
    "next_check_date": "다음 확인일",
    "status": "확인 상태",
}

COLUMN_ALIASES = {
    "patient_code": ["patient_code", "환자", "환자명", "환자 식별 정보", "식별정보"],
    "ward": ["ward", "병동", "구분", "병동/구분"],
    "lab_date": ["lab_date", "혈액검사일", "검사일", "혈액 검사일"],
    "prescription_check_date": ["prescription_check_date", "처방확인일", "처방 확인일"],
    "result_visit_date": ["result_visit_date", "결과진료일", "결과 진료일", "진료일"],
    "notes": ["notes", "특이사항", "메모", "비고"],
    "next_check_date": ["next_check_date", "다음확인일", "다음 확인일"],
    "status": ["status", "상태", "확인상태", "확인 상태"],
}

DATE_COLUMNS = ["lab_date", "prescription_check_date", "result_visit_date", "next_check_date"]
STATUS_OPTIONS = ["확인 전", "확인 완료"]


def get_sample_data() -> pd.DataFrame:
    today = date.today()
    rows = [
        {
            "patient_code": "김OO",
            "ward": "인공신장실 A",
            "lab_date": today,
            "prescription_check_date": today,
            "result_visit_date": today,
            "notes": "월간 혈액검사 결과 확인 예정",
            "next_check_date": today,
            "status": "확인 전",
        },
        {
            "patient_code": "이OO",
            "ward": "병동 5W",
            "lab_date": today,
            "prescription_check_date": today,
            "result_visit_date": today,
            "notes": "퇴원 전 일정 재확인 필요",
            "next_check_date": today,
            "status": "확인 전",
        },
        {
            "patient_code": "박OO",
            "ward": "외래",
            "lab_date": today,
            "prescription_check_date": today,
            "result_visit_date": today,
            "notes": "다음 방문일에 체크",
            "next_check_date": today,
            "status": "확인 완료",
        },
    ]
    return normalize_schedule(pd.DataFrame(rows))


def find_logo() -> Path | None:
    search_roots = [Path.cwd(), Path.cwd() / "assets"]
    keywords = ["logo", "brand", "icon", "로고"]
    extensions = {".png", ".jpg", ".jpeg", ".webp"}

    for root in search_roots:
        if not root.exists():
            continue
        for path in root.iterdir():
            name = path.name.lower()
            if path.suffix.lower() in extensions and any(keyword in name for keyword in keywords):
                return path
    return None


def normalize_date(value) -> str:
    if pd.isna(value) or value == "":
        return ""
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return str(value)
    return parsed.strftime("%Y-%m-%d")


def normalize_schedule(data: pd.DataFrame) -> pd.DataFrame:
    normalized = pd.DataFrame()

    for field, aliases in COLUMN_ALIASES.items():
        matched_column = next((column for column in data.columns if str(column).strip() in aliases), None)
        normalized[field] = data[matched_column] if matched_column is not None else ""

    for column in DATE_COLUMNS:
        normalized[column] = normalized[column].apply(normalize_date)

    normalized["status"] = normalized["status"].replace("", "확인 전").fillna("확인 전")
    return normalized[list(FIELDS.keys())]


def read_uploaded_schedule(uploaded_file) -> pd.DataFrame:
    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix == ".csv":
        data = pd.read_csv(uploaded_file)
    elif suffix in {".xlsx", ".xls"}:
        data = pd.read_excel(uploaded_file)
    else:
        raise ValueError("CSV 또는 Excel 파일만 업로드할 수 있습니다.")
    return normalize_schedule(data)


def add_schedule(row: dict) -> None:
    st.session_state.schedules = pd.concat(
        [st.session_state.schedules, normalize_schedule(pd.DataFrame([row]))],
        ignore_index=True,
    )


def get_today_tasks(data: pd.DataFrame) -> pd.DataFrame:
    today_text = date.today().strftime("%Y-%m-%d")
    if data.empty:
        return data

    mask = pd.Series(False, index=data.index)
    for column in DATE_COLUMNS:
        mask = mask | (data[column] == today_text)
    return data[mask].copy()


def get_upcoming_tasks(data: pd.DataFrame) -> pd.DataFrame:
    if data.empty:
        return data

    today = pd.Timestamp(date.today())
    upcoming = data.copy()
    upcoming["_next"] = pd.to_datetime(upcoming["next_check_date"], errors="coerce")
    upcoming = upcoming[upcoming["_next"].notna() & (upcoming["_next"] >= today)]
    upcoming = upcoming.sort_values("_next").head(5).drop(columns=["_next"])
    return upcoming


def to_download_frame(data: pd.DataFrame) -> pd.DataFrame:
    return data.rename(columns=FIELDS)


def make_txt(data: pd.DataFrame) -> str:
    if data.empty:
        return "등록된 일정이 없습니다."

    lines = [APP_TITLE, f"다운로드 시각: {datetime.now().strftime('%Y-%m-%d %H:%M')}", ""]
    for index, row in data.reset_index(drop=True).iterrows():
        lines.append(f"{index + 1}. {row['patient_code']} / {row['ward']}")
        lines.append(f"   혈액검사일: {row['lab_date']}")
        lines.append(f"   처방 확인일: {row['prescription_check_date']}")
        lines.append(f"   결과 진료일: {row['result_visit_date']}")
        lines.append(f"   다음 확인일: {row['next_check_date']}")
        lines.append(f"   확인 상태: {row['status']}")
        lines.append(f"   특이사항: {row['notes']}")
        lines.append("")
    return "\n".join(lines)


def initialize_state() -> None:
    if "schedules" not in st.session_state:
        st.session_state.schedules = normalize_schedule(pd.DataFrame(columns=FIELDS.keys()))


def render_header() -> None:
    logo_path = find_logo()
    left, right = st.columns([1, 5], vertical_alignment="center")
    if logo_path:
        left.image(str(logo_path), width=96)
    right.title(APP_TITLE)
    right.caption("환자별 혈액검사일, 처방 확인일, 결과 진료일, 특이사항, 다음 확인일을 한눈에 정리합니다.")

    st.info(
        "개인정보 보호: 실제 환자 전체 이름, 주민등록번호, 연락처, 세부 진단명은 입력하지 말고 "
        "병원 내부 기준에 맞는 최소 식별 정보만 사용하세요. 이 앱은 일정 정리용이며 진단이나 처방 추천을 하지 않습니다.",
        icon="ℹ️",
    )


def render_input_form() -> None:
    st.subheader("일정 입력")
    with st.form("schedule_form", clear_on_submit=True):
        first, second = st.columns(2)
        patient_code = first.text_input("환자 식별 정보", placeholder="예: 김OO, 병동 코드, 차트 약식번호")
        ward = second.text_input("병동/구분", placeholder="예: 인공신장실 A, 병동 5W, 외래")

        dates_1, dates_2, dates_3, dates_4 = st.columns(4)
        lab_date = dates_1.date_input("혈액검사일", value=date.today())
        prescription_check_date = dates_2.date_input("처방 확인일", value=date.today())
        result_visit_date = dates_3.date_input("결과 진료일", value=date.today())
        next_check_date = dates_4.date_input("다음 확인일", value=date.today())

        notes = st.text_area("특이사항", placeholder="일정 확인에 필요한 최소 내용만 입력하세요.")
        status = st.radio("확인 상태", STATUS_OPTIONS, horizontal=True)
        submitted = st.form_submit_button("일정 추가", width="stretch")

    if submitted:
        if not patient_code.strip():
            st.warning("환자 식별 정보를 입력해 주세요.")
            return
        add_schedule(
            {
                "patient_code": patient_code.strip(),
                "ward": ward.strip(),
                "lab_date": lab_date,
                "prescription_check_date": prescription_check_date,
                "result_visit_date": result_visit_date,
                "notes": notes.strip(),
                "next_check_date": next_check_date,
                "status": status,
            }
        )
        st.success("일정이 추가되었습니다.")


def render_file_tools() -> None:
    st.subheader("샘플 및 파일")
    sample_col, upload_col = st.columns([1, 2])

    if sample_col.button("샘플 일정 불러오기", width="stretch"):
        st.session_state.schedules = pd.concat(
            [st.session_state.schedules, get_sample_data()],
            ignore_index=True,
        )
        st.success("가상 샘플 일정이 추가되었습니다.")

    uploaded_file = upload_col.file_uploader("CSV 또는 Excel 일정 파일 업로드", type=["csv", "xlsx", "xls"])
    if uploaded_file:
        try:
            uploaded_data = read_uploaded_schedule(uploaded_file)
            st.session_state.schedules = pd.concat(
                [st.session_state.schedules, uploaded_data],
                ignore_index=True,
            )
            st.success(f"{len(uploaded_data)}건을 불러왔습니다.")
        except Exception as exc:
            st.error(f"파일을 읽지 못했습니다. 열 이름과 파일 형식을 확인해 주세요. ({exc})")


def render_schedule_tables() -> None:
    data = st.session_state.schedules
    today_tasks = get_today_tasks(data)
    upcoming_tasks = get_upcoming_tasks(data)

    total_count = len(data)
    today_count = len(today_tasks)
    unchecked_count = int((data["status"] == "확인 전").sum()) if not data.empty else 0

    m1, m2, m3 = st.columns(3)
    m1.metric("전체 일정", total_count)
    m2.metric("오늘 확인", today_count)
    m3.metric("확인 전", unchecked_count)

    st.subheader("오늘 확인해야 할 일정")
    if today_tasks.empty:
        st.caption("오늘 날짜와 같은 혈액검사일, 처방 확인일, 결과 진료일, 다음 확인일이 없습니다.")
    else:
        st.dataframe(to_download_frame(today_tasks), width="stretch", hide_index=True)

    st.subheader("다가오는 다음 확인일")
    if upcoming_tasks.empty:
        st.caption("예정된 다음 확인일이 없습니다.")
    else:
        st.dataframe(to_download_frame(upcoming_tasks), width="stretch", hide_index=True)

    st.subheader("전체 환자 일정")
    if data.empty:
        st.caption("아직 등록된 일정이 없습니다. 샘플을 불러오거나 새 일정을 추가해 보세요.")
    else:
        st.dataframe(to_download_frame(data), width="stretch", hide_index=True)


def render_downloads() -> None:
    data = st.session_state.schedules
    csv_buffer = StringIO()
    to_download_frame(data).to_csv(csv_buffer, index=False, encoding="utf-8-sig")

    csv_col, txt_col = st.columns(2)
    csv_col.download_button(
        "전체 일정 CSV 다운로드",
        csv_buffer.getvalue().encode("utf-8-sig"),
        file_name="dialysis_schedule.csv",
        mime="text/csv",
        width="stretch",
        disabled=data.empty,
    )
    txt_col.download_button(
        "전체 일정 TXT 다운로드",
        make_txt(data),
        file_name="dialysis_schedule.txt",
        mime="text/plain",
        width="stretch",
        disabled=data.empty,
    )


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="📋", layout="wide")
    initialize_state()
    render_header()
    render_input_form()
    render_file_tools()
    render_schedule_tables()
    render_downloads()


if __name__ == "__main__":
    main()
