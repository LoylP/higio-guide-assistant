from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from retrieval.excel_process import (
    get_service_by_id,
    load_assets_df,
    load_services_df,
    replace_asset_placeholders,
)
from retrieval.hybrid_search import HybridGuideSearch, detect_language
from assistant.openai_client import OpenAIClient


class GuideChatService:
    def __init__(self) -> None:
        self.services_df = load_services_df(active_only=True)
        self.assets_df = load_assets_df()
        self.retriever = HybridGuideSearch(self.services_df)
        self.llm = OpenAIClient()

    def select_candidate_with_llm(self, query: str, candidates: List[dict]) -> dict:
        system_prompt = """
Bạn là trợ lý chọn hướng dẫn phù hợp nhất cho HigioCloud.

Nhiệm vụ:
- Chỉ chọn 1 service phù hợp nhất từ danh sách candidate đã cho.
- Không được tự tạo service mới.
- Ưu tiên candidate khớp rõ với yêu cầu người dùng nhất.
- Trả về JSON hợp lệ duy nhất, không thêm giải thích ngoài JSON.

Định dạng bắt buộc:
{
  "chosen_service_id": "...",
  "reason": "..."
}
""".strip()

        compact_candidates = []
        for item in candidates:
            compact_candidates.append(
                {
                    "service_id": item.get("service_id", ""),
                    "service_name": item.get("service_name", ""),
                    "summary": item.get("summary", ""),
                    "tags": item.get("tags", ""),
                    "category": item.get("category", ""),
                    "subcategory": item.get("subcategory", ""),
                    "score": round(float(item.get("final_score", 0.0)), 4),
                }
            )

        user_prompt = (
            f"Câu hỏi người dùng:\n{query}\n\n"
            f"Danh sách candidate:\n{json.dumps(compact_candidates, ensure_ascii=False, indent=2)}"
        )

        raw = self.llm.chat(system_prompt=system_prompt, user_prompt=user_prompt)

        try:
            data = json.loads(raw)
            if "chosen_service_id" not in data:
                raise ValueError("Missing chosen_service_id")
            return data
        except Exception:
            top = candidates[0] if candidates else {}
            return {
                "chosen_service_id": top.get("service_id", ""),
                "reason": "Fallback to top retrieval result because JSON parsing failed.",
            }

    def _build_image_status_map(self, image_items: List[dict]) -> Dict[str, bool]:
        image_map: Dict[str, bool] = {}
        for item in image_items:
            relative_path = item.get("relative_path", "")
            exists = bool(item.get("exists", False))
            if relative_path:
                image_map[relative_path] = exists
        return image_map

    def _replace_markdown_images_with_text(self, text: str, image_items: List[dict]) -> str:
        """
        Convert markdown image syntax like:
        ![Bước 1](COMPUTE/VM/002/step1.png)
        into:
        - COMPUTE/VM/002/step1.png | exists=True
        """
        image_status_map = self._build_image_status_map(image_items)

        pattern = r"!\[[^\]]*\]\(([^)]+)\)"

        def repl(match: re.Match) -> str:
            path = match.group(1).strip()
            exists = image_status_map.get(path, False)
            return f"- {path} | exists={exists}"

        text = re.sub(pattern, repl, text)

        # Nếu model in path riêng lẻ mà không có markdown image,
        # giữ nguyên text đó.
        return text

    def _append_missing_image_lines(self, text: str, image_items: List[dict], language: str) -> str:
        """
        Nếu LLM không nhắc tới một số image path nào đó, append thêm cuối câu trả lời.
        """
        missing_lines = []
        for item in image_items:
            path = item.get("relative_path", "")
            exists = bool(item.get("exists", False))
            line = f"- {path} | exists={exists}"
            if path and path not in text:
                missing_lines.append(line)

        if missing_lines:
            if language == "vi":
                text += "\n\nHình minh họa:\n" + "\n".join(missing_lines)
            else:
                text += "\n\nReference images:\n" + "\n".join(missing_lines)

        return text

    def build_final_answer(
        self,
        language: str,
        user_query: str,
        chosen_service: dict,
        rendered_guideline: str,
        image_items: List[dict],
    ) -> str:
        system_prompt = """
Bạn là chatbot hỗ trợ tra cứu hướng dẫn HigioCloud.

Yêu cầu trả lời:
- Chủ yếu hỗ trợ bằng tiếng Việt.
- Tuy nhiên, phải trả lời đúng ngôn ngữ người dùng:
  - nếu người dùng hỏi bằng tiếng Việt thì trả lời bằng tiếng Việt
  - nếu người dùng hỏi bằng tiếng Anh thì trả lời bằng tiếng Anh
- Chỉ dựa trên nội dung hướng dẫn được cung cấp.
- Không tự bịa thêm bước hoặc thông tin ngoài guideline.
- Viết lại cho tự nhiên, dễ hiểu, ngắn gọn hơn.
- Không cần lặp lại tất cả nguyên văn guideline.
- Không dùng markdown image như ![...](...).
- Với mỗi hình minh họa, hãy chèn đúng dòng text theo format:
  - RELATIVE_PATH | exists=True
  hoặc
  - RELATIVE_PATH | exists=False
- Giữ nguyên đường dẫn ảnh minh họa.
- Có thể trình bày theo từng bước cho dễ làm theo.
""".strip()

        image_lines = [
            f"- {item['relative_path']} | exists={item['exists']}"
            for item in image_items
        ]

        if language == "vi":
            style_instruction = (
                "Trả lời bằng tiếng Việt tự nhiên, dễ hiểu, ngắn gọn và thân thiện."
            )
        else:
            style_instruction = (
                "Answer in natural English, concise and easy to follow."
            )

        user_prompt = json.dumps(
            {
                "language": language,
                "style_instruction": style_instruction,
                "user_query": user_query,
                "service_name": chosen_service.get("service_name", ""),
                "summary": chosen_service.get("summary", ""),
                "guideline": rendered_guideline,
                "image_lines": image_lines,
            },
            ensure_ascii=False,
            indent=2,
        )

        answer = self.llm.chat(system_prompt=system_prompt, user_prompt=user_prompt).strip()

        # Chặn trường hợp model vẫn trả markdown image
        answer = self._replace_markdown_images_with_text(answer, image_items)

        # Nếu model bỏ sót image path thì append cuối
        answer = self._append_missing_image_lines(answer, image_items, language)

        return answer

    def answer(self, query: str, top_k: int = 10) -> Dict[str, Any]:
        query = (query or "").strip()

        if not query:
            return {
                "ok": False,
                "message": "Vui lòng nhập câu hỏi.",
                "suggestions": [],
            }

        language = detect_language(query)
        candidates = self.retriever.search(query, top_k=top_k)

        if not candidates:
            return {
                "ok": False,
                "language": language,
                "message": (
                    "Không tìm thấy hướng dẫn phù hợp."
                    if language == "vi"
                    else "No matching guide found."
                ),
                "suggestions": [],
            }

        selection = self.select_candidate_with_llm(query, candidates)
        chosen_service_id = selection.get("chosen_service_id", "")
        chosen_service = get_service_by_id(self.services_df, chosen_service_id)

        if not chosen_service:
            chosen_service = candidates[0]

        rendered_guideline, image_items = replace_asset_placeholders(
            guideline=str(chosen_service.get("guideline", "")),
            assets_df=self.assets_df,
            include_marker=False,
        )

        answer_text = self.build_final_answer(
            language=language,
            user_query=query,
            chosen_service=chosen_service,
            rendered_guideline=rendered_guideline,
            image_items=image_items,
        )

        suggestions = [
            {
                "service_id": c.get("service_id", ""),
                "service_name": c.get("service_name", ""),
                "score": round(float(c.get("final_score", 0.0)), 4),
            }
            for c in candidates[:3]
        ]

        return {
            "ok": True,
            "language": language,
            "matched_service_id": chosen_service.get("service_id", ""),
            "matched_service_name": chosen_service.get("service_name", ""),
            "summary": chosen_service.get("summary", ""),
            "retrieval_score": round(float(candidates[0].get("final_score", 0.0)), 4),
            "selection_reason": selection.get("reason", ""),
            "answer": answer_text,
            "rendered": answer_text,
            "raw_guideline": rendered_guideline,
            "images": image_items,
            "suggestions": suggestions,
        }