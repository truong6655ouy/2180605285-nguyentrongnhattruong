
import re
from io import BytesIO
from typing import Any

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph


# =========================================================
# CẤU HÌNH
# =========================================================

STUDENT_ID = "2180605285"

TAG_PATTERN = re.compile(
    rf"\[{STUDENT_ID}_([A-Z_]+)\]",
    re.IGNORECASE,
)

QUESTION_PATTERN = re.compile(
    r"\bQ\s*(\d{3})\b",
    re.IGNORECASE,
)

# Nhận dạng đáp án dạng:
# A. Nội dung
# A) Nội dung
# (A) Nội dung
# [A] Nội dung
# A: Nội dung
# OCR có thể nhận nhầm B thành 8.
OPTION_LINE_PATTERN = re.compile(
    r"^\s*[\(\[]?\s*([A-D8])\s*[\)\].:]?\s*(.*?)\s*$",
    re.IGNORECASE,
)

OPTION_INLINE_PATTERN = re.compile(
    r"(?<!\w)(?:\(\s*([A-D])\s*\)|"
    r"\[\s*([A-D])\s*\]|"
    r"([A-D])\s*[\).:])\s*",
    re.IGNORECASE,
)

VALID_OPTIONS = {"A", "B", "C", "D"}


# =========================================================
# WORD EXAM PARSER
# =========================================================

class WordExamParser:
    """
    Đọc, phân tích, kiểm tra và chuẩn hóa đề TOEIC từ DOCX.

    Hỗ trợ:
    - Part 5: QUESTION trước ANSWER.
    - Part 6: ANSWER/CORRECT/HINT có thể xuất hiện trước QUESTION.
    - Part 7: câu hỏi liên kết với nhóm bài đọc.
    - Nội dung paragraph và table.
    - Kiểm tra 100 câu từ Q101 đến Q200.
    - Kiểm tra đáp án A, B, C, D.
    """

    def __init__(self, file_content: bytes):
        if not file_content:
            raise ValueError("File Word không có nội dung.")

        self.file_content = file_content

        try:
            self.document = Document(BytesIO(file_content))
        except Exception as exc:
            raise ValueError(
                f"Không thể mở file DOCX: {exc}"
            ) from exc

    # =====================================================
    # 1. ĐỌC NỘI DUNG WORD
    # =====================================================

    def extract_lines(self) -> list[str]:
        """
        Đọc paragraph và table theo thứ tự xuất hiện
        trong tài liệu Word.
        """

        lines: list[str] = []

        for block in self.document.iter_inner_content():

            if isinstance(block, Paragraph):
                text = block.text.strip()

                if text:
                    lines.append(text)

            elif isinstance(block, Table):
                for row in block.rows:
                    for cell in row.cells:

                        text = cell.text.strip()

                        if text:
                            for line in text.splitlines():
                                line = line.strip()

                                if line:
                                    lines.append(line)

        return lines

    # =====================================================
    # 2. KIỂM TRA MÃ SINH VIÊN
    # =====================================================

    @staticmethod
    def validate_student_id(lines: list[str]) -> bool:
        """
        Kiểm tra mã sinh viên xuất hiện trong tài liệu.
        """

        content = "\n".join(lines)

        return STUDENT_ID in content

    # =====================================================
    # 3. TÁCH TAG
    # =====================================================

    @staticmethod
    def extract_tags(
        lines: list[str],
    ) -> list[dict[str, Any]]:
        """
        Tách nội dung theo từng tag.

        Nội dung sau một tag sẽ được thu thập cho đến
        khi gặp tag tiếp theo.

        Ví dụ:

        [2180605285_QUESTION] Q101
        Nội dung câu hỏi

        [2180605285_ANSWER]
        A. ...
        B. ...
        """

        blocks: list[dict[str, Any]] = []

        current: dict[str, Any] | None = None

        def save_current():
            nonlocal current

            if current is None:
                return

            current["value"] = "\n".join(
                current.pop("content")
            ).strip()

            blocks.append(current)
            current = None

        for index, line in enumerate(lines):

            match = TAG_PATTERN.search(line)

            if match:

                save_current()

                current = {
                    "index": index,
                    "tag": match.group(1).upper(),
                    "content": [],
                }

                inline_value = line[match.end():].strip()

                if inline_value:
                    current["content"].append(inline_value)

            elif current is not None:
                current["content"].append(line)

        save_current()

        return blocks

    # =====================================================
    # 4. CHUẨN HÓA NỘI DUNG
    # =====================================================

    @staticmethod
    def _clean_text(value: str | None) -> str:
        if not value:
            return ""

        lines = [
            re.sub(r"\s+", " ", line).strip()
            for line in value.splitlines()
        ]

        return "\n".join(
            line for line in lines if line
        ).strip()

    @staticmethod
    def _normalize_boolean(value: str) -> bool:
        return value.strip().lower() in {
            "true",
            "1",
            "yes",
            "y",
            "co",
            "có",
        }

    @staticmethod
    def _infer_part(question_number: int) -> int:
        """
        TOEIC Reading:
        Part 5: 101-130
        Part 6: 131-146
        Part 7: 147-200
        """

        if 101 <= question_number <= 130:
            return 5

        if 131 <= question_number <= 146:
            return 6

        if 147 <= question_number <= 200:
            return 7

        return 0

    # =====================================================
    # 5. PHÂN TÍCH ĐÁP ÁN
    # =====================================================

    @staticmethod
    def _parse_options(value: str) -> dict[str, str]:
        """
        Tách đáp án A, B, C, D.

        Hỗ trợ nhiều dòng và nhiều lựa chọn trên cùng dòng.
        Các lựa chọn OCR nhận nhầm số 8 thành B được chuẩn hóa.

        Ví dụ:
        A. First option
        B. Second option

        Hoặc:
        A) First option B) Second option
        """

        options: dict[str, str] = {}

        current_label: str | None = None
        current_content: list[str] = []

        def save_current():
            nonlocal current_label, current_content

            if current_label is None:
                return

            content = " ".join(
                part.strip()
                for part in current_content
                if part.strip()
            ).strip()

            if content:
                if current_label in options:
                    options[current_label] += " " + content
                else:
                    options[current_label] = content

            current_label = None
            current_content = []

        for raw_line in value.splitlines():

            line = raw_line.strip()

            if not line:
                continue

            # Trường hợp mỗi đáp án nằm trên một dòng.
            line_match = OPTION_LINE_PATTERN.match(line)

            if line_match:
                label = line_match.group(1).upper()
                label = "B" if label == "8" else label

                if label in VALID_OPTIONS:
                    save_current()

                    current_label = label

                    content = line_match.group(2).strip()

                    if content:
                        current_content = [content]

                    continue

            # Trường hợp nhiều đáp án nằm trên cùng dòng.
            matches = list(OPTION_INLINE_PATTERN.finditer(line))

            if matches:
                first_match = matches[0]

                prefix = line[:first_match.start()].strip()

                if prefix and current_label:
                    current_content.append(prefix)

                for index, match in enumerate(matches):

                    label = next(
                        (
                            group
                            for group in match.groups()
                            if group
                        ),
                        None,
                    )

                    if not label:
                        continue

                    label = label.upper()

                    if label not in VALID_OPTIONS:
                        continue

                    save_current()

                    current_label = label

                    next_start = (
                        matches[index + 1].start()
                        if index + 1 < len(matches)
                        else len(line)
                    )

                    content = line[match.end():next_start].strip()

                    if content:
                        current_content = [content]

                continue

            # Dòng nối tiếp của đáp án hiện tại.
            if current_label:
                current_content.append(line)

        save_current()

        return options

    # =====================================================
    # 6. TẠO CẤU TRÚC CÂU HỎI
    # =====================================================

    @staticmethod
    def _new_question(question_number: int) -> dict[str, Any]:

        return {
            "number": question_number,
            "part": WordExamParser._infer_part(question_number),
            "content": "",
            "options": {},
            "correct_answer": None,
            "explanation": None,
            "shuffle_question": False,
            "shuffle_answer": False,
            "group_id": None,
            "source_page": None,
        }

    @staticmethod
    def _new_answer_slot() -> dict[str, Any]:

        return {
            "options": {},
            "correct_answer": None,
            "explanation": None,
            "shuffle_question": False,
            "shuffle_answer": False,
        }

    @staticmethod
    def _apply_answer_slot(
        question: dict[str, Any],
        slot: dict[str, Any],
    ) -> None:

        question["options"] = slot["options"]
        question["correct_answer"] = slot["correct_answer"]
        question["explanation"] = slot["explanation"]
        question["shuffle_question"] = slot["shuffle_question"]
        question["shuffle_answer"] = slot["shuffle_answer"]

    # =====================================================
    # 7. XÁC ĐỊNH ĐỐI TƯỢNG NHẬN TAG ĐÁP ÁN
    # =====================================================

    @staticmethod
    def _set_answer_value(
        target: dict[str, Any],
        tag: str,
        value: str,
        errors: list[str],
    ) -> None:
        """
        Gán CORRECT, HINT, SHUFFLE cho câu hỏi
        hoặc bộ đáp án đang chờ ghép.
        """

        if tag == "CORRECT":

            answer = value.strip().upper()

            # Ignore instructional placeholder text printed beside the tag.
            if not re.fullmatch(r"[ABCD8]", answer):
                return

            # OCR có thể nhận nhầm 8 thành B.
            if answer == "8":
                answer = "B"

            if answer not in VALID_OPTIONS:
                errors.append(
                    f"Đáp án CORRECT không hợp lệ: {value}"
                )
                return

            target["correct_answer"] = answer

        elif tag == "HINT":

            target["explanation"] = (
                value.strip() or None
            )

        elif tag == "SHUFFLE_QUESTION":

            target["shuffle_question"] = (
                WordExamParser._normalize_boolean(value)
            )

        elif tag == "SHUFFLE_ANSWER":

            target["shuffle_answer"] = (
                WordExamParser._normalize_boolean(value)
            )

    # =====================================================
    # 8. KIỂM TRA MỘT CÂU HỎI
    # =====================================================

    @staticmethod
    def _validate_question(
        question: dict[str, Any],
        errors: list[str],
    ) -> None:

        number = question["number"]
        prefix = f"Câu {number}"

        content = question.get("content") or ""

        if not content.strip():
            errors.append(
                f"{prefix}: thiếu nội dung câu hỏi."
            )

        options = question.get("options") or {}

        labels = set(options.keys())

        if labels != VALID_OPTIONS:
            missing = sorted(VALID_OPTIONS - labels)
            unexpected = sorted(labels - VALID_OPTIONS)

            errors.append(
                f"{prefix}: đáp án không hợp lệ. "
                f"Thiếu: {missing}; thừa: {unexpected}."
            )

        for label, option_content in options.items():

            if not option_content.strip():
                errors.append(
                    f"{prefix}: đáp án {label} bị trống."
                )

        correct_answer = question.get("correct_answer")

        if correct_answer not in VALID_OPTIONS:
            errors.append(
                f"{prefix}: đáp án đúng không hợp lệ."
            )

        elif correct_answer not in labels:
            errors.append(
                f"{prefix}: đáp án đúng không tồn tại."
            )

        if not question.get("explanation"):
            errors.append(
                f"{prefix}: thiếu gợi ý giải thích."
            )

    # =====================================================
    # 9. PHÂN TÍCH CÂU HỎI VÀ NHÓM BÀI ĐỌC
    # =====================================================

    def parse_questions(
        self,
        tags: list[dict[str, Any]],
    ) -> tuple[
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[str],
    ]:

        questions: list[dict[str, Any]] = []
        groups: list[dict[str, Any]] = []
        errors: list[str] = []

        current_group: dict[str, Any] | None = None
        current_question: dict[str, Any] | None = None

        # Các bộ đáp án xuất hiện trước QUESTION.
        pending_slots: list[dict[str, Any]] = []

        # Đối tượng gần nhất nhận CORRECT/HINT/SHUFFLE.
        active_target: dict[str, Any] | None = None

        # Kiểm tra tag ANSWER đã xuất hiện chưa.
        current_question_has_answer = False

        for item in tags:

            tag = item["tag"].upper()
            value = item.get("value", "").strip()

            # -------------------------------------------------
            # PART
            # -------------------------------------------------

            if tag == "PART":

                match = re.search(r"\b([567])\b", value)

                if match:
                    # Part được suy ra theo số câu hỏi khi tạo câu.
                    # Tag PART chỉ dùng làm thông tin cấu trúc.
                    pass

            # -------------------------------------------------
            # GROUP_START
            # -------------------------------------------------

            elif tag == "GROUP_START":

                if current_group is not None:
                    errors.append(
                        "Nhóm bài đọc bị lồng nhau: "
                        f"{current_group['tag']}"
                    )
                    continue

                group_lines = value.splitlines()

                group_id = (
                    group_lines[0].strip()
                    if group_lines
                    else ""
                )

                if not group_id:
                    errors.append(
                        "GROUP_START thiếu mã nhóm."
                    )
                    continue

                passage = self._clean_text(
                    "\n".join(group_lines[1:])
                )

                current_group = {
                    "tag": group_id,
                    "part": 7,
                    "passage": passage,
                    "questions": [],
                }

                current_question = None
                active_target = None
                current_question_has_answer = False

            # -------------------------------------------------
            # GROUP_END
            # -------------------------------------------------

            elif tag == "GROUP_END":

                end_lines = value.splitlines()

                end_group_id = (
                    end_lines[0].strip()
                    if end_lines
                    else ""
                )

                if current_group is None:

                    errors.append(
                        "GROUP_END không có GROUP_START: "
                        f"{end_group_id}"
                    )

                elif current_group["tag"] != end_group_id:

                    errors.append(
                        "Mã nhóm không khớp: "
                        f"{current_group['tag']} và {end_group_id}"
                    )

                else:

                    # Question records may appear after GROUP_END in Part 7.
                    # Link them by the numeric range in the group ID below.
                    groups.append(current_group)

                current_group = None
                current_question = None
                active_target = None
                current_question_has_answer = False
                pending_slots = []

            # -------------------------------------------------
            # QUESTION
            # -------------------------------------------------

            elif tag == "QUESTION":

                match = QUESTION_PATTERN.search(value)

                if not match:
                    # Bỏ qua tag hướng dẫn không có mã câu.
                    continue

                number = int(match.group(1))

                question = self._new_question(number)

                question_content = QUESTION_PATTERN.sub(
                    "",
                    value,
                    count=1,
                ).strip()

                question["content"] = self._clean_text(
                    question_content
                )

                if current_group is not None:

                    question["group_id"] = current_group["tag"]

                    current_group["questions"].append(number)

                    # Part 6/7 xác định theo số câu.
                    current_group["part"] = question["part"]

                # Ghép bộ đáp án đã xuất hiện trước QUESTION.
                if pending_slots:

                    slot = pending_slots.pop(0)

                    self._apply_answer_slot(
                        question,
                        slot,
                    )

                    current_question_has_answer = True

                else:

                    current_question_has_answer = False

                questions.append(question)

                current_question = question
                active_target = question

            # -------------------------------------------------
            # ANSWER
            # -------------------------------------------------

            elif tag == "ANSWER":

                slot = self._new_answer_slot()

                slot["options"] = self._parse_options(value)

                if current_question is not None:

                    if current_question_has_answer:
                        # ANSWER mới xuất hiện trước QUESTION tiếp theo:
                        # coi đây là bộ đáp án chờ.
                        pending_slots.append(slot)

                        current_question = None
                        active_target = slot

                    else:

                        current_question["options"] = slot["options"]

                        current_question_has_answer = True

                        active_target = current_question

                else:

                    pending_slots.append(slot)

                    active_target = slot

            # -------------------------------------------------
            # CORRECT
            # -------------------------------------------------

            elif tag == "CORRECT":

                if active_target is None:

                    errors.append(
                        "CORRECT không có câu hỏi hoặc "
                        "bộ đáp án tương ứng."
                    )

                else:

                    self._set_answer_value(
                        active_target,
                        tag,
                        value,
                        errors,
                    )

            # -------------------------------------------------
            # HINT
            # -------------------------------------------------

            elif tag == "HINT":

                if active_target is None:

                    errors.append(
                        "HINT không có câu hỏi hoặc "
                        "bộ đáp án tương ứng."
                    )

                else:

                    self._set_answer_value(
                        active_target,
                        tag,
                        value,
                        errors,
                    )

            # -------------------------------------------------
            # SHUFFLE_QUESTION
            # -------------------------------------------------

            elif tag == "SHUFFLE_QUESTION":

                if active_target is None:

                    errors.append(
                        "SHUFFLE_QUESTION không có đối tượng tương ứng."
                    )

                else:

                    self._set_answer_value(
                        active_target,
                        tag,
                        value,
                        errors,
                    )

            # -------------------------------------------------
            # SHUFFLE_ANSWER
            # -------------------------------------------------

            elif tag == "SHUFFLE_ANSWER":

                if active_target is None:

                    errors.append(
                        "SHUFFLE_ANSWER không có đối tượng tương ứng."
                    )

                else:

                    self._set_answer_value(
                        active_target,
                        tag,
                        value,
                        errors,
                    )

            # -------------------------------------------------
            # SOURCE_PAGE
            # -------------------------------------------------

            elif tag == "SOURCE_PAGE":

                if current_question is not None:

                    page_match = re.search(r"\d+", value)

                    if page_match:

                        current_question["source_page"] = int(
                            page_match.group()
                        )

            # -------------------------------------------------
            # CÁC TAG KHÁC
            # -------------------------------------------------

            else:
                # Giữ nguyên tag trong kết quả analyze.
                # Các tag không thuộc nghiệp vụ hiện tại
                # không làm thay đổi câu hỏi.
                continue

        # -----------------------------------------------------
        # KIỂM TRA NHÓM CHƯA KẾT THÚC
        # -----------------------------------------------------

        if current_group is not None:

            errors.append(
                f"Nhóm chưa kết thúc: {current_group['tag']}"
            )

        # -----------------------------------------------------
        # KIỂM TRA BỘ ĐÁP ÁN CHƯA GHÉP
        # -----------------------------------------------------

        if pending_slots:

            errors.append(
                f"Còn {len(pending_slots)} bộ đáp án "
                "chưa ghép được câu hỏi."
            )

        # -----------------------------------------------------
        # LIÊN KẾT NHÓM THEO DẢI SỐ CÂU (Part 6/7)
        # -----------------------------------------------------

        for group in groups:
            range_match = re.search(r"GROUP_(\d{3})_(\d{3})", group["tag"])
            if not range_match:
                continue
            first, last = map(int, range_match.groups())
            group["questions"] = [q["number"] for q in questions if first <= q["number"] <= last]
            for question in questions:
                if first <= question["number"] <= last:
                    question["group_id"] = group["tag"]
                    group["part"] = question["part"]

        # -----------------------------------------------------
        # KIỂM TRA CÁC CÂU HỎI
        # -----------------------------------------------------

        for question in questions:

            self._validate_question(
                question,
                errors,
            )

        # -----------------------------------------------------
        # KIỂM TRA NHÓM CÂU HỎI
        # -----------------------------------------------------

        group_tags = [
            group["tag"]
            for group in groups
        ]

        if len(group_tags) != len(set(group_tags)):

            errors.append(
                "Mã nhóm bài đọc bị trùng."
            )

        return questions, groups, errors

    # =====================================================
    # 10. KIỂM TRA CẤU TRÚC ĐỀ THI
    # =====================================================

    @staticmethod
    def validate_structure(
        tags: list[dict[str, Any]],
    ) -> dict[str, Any]:

        question_ids: list[int] = []

        for item in tags:

            if item["tag"] != "QUESTION":
                continue

            match = QUESTION_PATTERN.search(
                item.get("value", "")
            )

            if match:
                question_ids.append(
                    int(match.group(1))
                )

        duplicates = sorted({
            number
            for number in question_ids
            if question_ids.count(number) > 1
        })

        expected = set(range(101, 201))
        actual = set(question_ids)

        missing = sorted(expected - actual)
        unexpected = sorted(actual - expected)

        errors: list[str] = []

        if duplicates:

            errors.append(
                f"Mã câu hỏi bị trùng: {duplicates}"
            )

        if missing:

            errors.append(
                f"Mã câu hỏi còn thiếu: {missing}"
            )

        if unexpected:

            errors.append(
                f"Mã câu hỏi ngoài phạm vi: {unexpected}"
            )

        if len(question_ids) != 100:

            errors.append(
                f"Số lượng câu hỏi phải là 100, "
                f"hiện tại là {len(question_ids)}."
            )

        return {
            "question_count": len(question_ids),
            "unique_question_count": len(actual),
            "duplicate_questions": duplicates,
            "missing_questions": missing,
            "unexpected_questions": unexpected,
            "group_count": sum(
                item["tag"] == "GROUP_START"
                for item in tags
            ),
            "errors": errors,
            "is_valid": (
                len(question_ids) == 100
                and len(actual) == 100
                and not duplicates
                and not missing
                and not unexpected
            ),
        }

    # =====================================================
    # 11. PHÂN TÍCH TOÀN BỘ FILE
    # =====================================================

    def analyze(self) -> dict[str, Any]:
        """
        Hàm chính được gọi từ API analyze-word
        và import-word.
        """

        lines = self.extract_lines()

        if not lines:

            raise ValueError(
                "Không tìm thấy nội dung trong file Word."
            )

        if not self.validate_student_id(lines):

            raise ValueError(
                f"Không tìm thấy mã sinh viên {STUDENT_ID}."
            )

        tags = self.extract_tags(lines)

        if not tags:

            raise ValueError(
                "Không tìm thấy tag hợp lệ trong file Word."
            )

        # Đếm số lượng từng loại tag.
        tag_counts: dict[str, int] = {}

        for item in tags:

            tag = item["tag"]

            tag_counts[tag] = (
                tag_counts.get(tag, 0) + 1
            )

        # Kiểm tra cấu trúc câu hỏi.
        structure = self.validate_structure(tags)

        # Phân tích câu hỏi và nhóm bài đọc.
        questions, groups, content_errors = (
            self.parse_questions(tags)
        )

        all_errors = (
            structure["errors"]
            + content_errors
        )

        validation = {
            **structure,
            "errors": all_errors,
            "is_valid": (
                structure["is_valid"]
                and not content_errors
            ),
        }

        # Thống kê theo Part.
        part_counts = {
            5: 0,
            6: 0,
            7: 0,
        }

        for question in questions:

            part = question["part"]

            if part in part_counts:
                part_counts[part] += 1

        # Kết quả phân tích.
        return {
            "student_id": STUDENT_ID,

            "paragraph_count": len(
                self.document.paragraphs
            ),

            "table_count": len(
                self.document.tables
            ),

            "line_count": len(lines),

            "tag_count": len(tags),

            "tag_counts": tag_counts,

            "part_counts": part_counts,

            "validation": validation,

            "questions": questions,

            "groups": groups,

            "lines": lines,

            "tags": tags,
        }
