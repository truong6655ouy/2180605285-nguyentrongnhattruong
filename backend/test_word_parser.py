
from pathlib import Path
from app.services.word_exam_parser import WordExamParser

# Đường dẫn đến file Word đề thi
file_path = Path("../TOEIC_Reading_v09_2180605285.docx")

if not file_path.exists():
    raise FileNotFoundError(
        f"Không tìm thấy file Word: {file_path.resolve()}"
    )

with open(file_path, "rb") as file:
    content = file.read()

parser = WordExamParser(content)
result = parser.analyze()

print("QUESTION TAGS:", result["tag_counts"].get("QUESTION"))
print("ANSWER TAGS:", result["tag_counts"].get("ANSWER"))
print("CORRECT TAGS:", result["tag_counts"].get("CORRECT"))
print("HINT TAGS:", result["tag_counts"].get("HINT"))

print("\nVALIDATION:")
print(result["validation"])

print("\nFIRST 30 TAGS:")
for item in result["tags"][:30]:
    print(item)
