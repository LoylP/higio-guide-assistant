from __future__ import annotations

import json
from typing import Any, Dict, List

from core.config import VIETNAMESE_CHARS
from retrieval.bm25_search import BM25GuideSearch
from retrieval.excel_process import (
    get_service_by_id,
    load_assets_df,
    load_services_df,
    replace_asset_placeholders,
)
from assistant.openai_client import OpenAIClient


class GuideChatService:
    def __init__(self) -> None:
        self.services_df = load_services_df(active_only=True)
        self.assets_df = load_assets_df()
        self.retriever = BM25GuideSearch(self.services_df)
        self.llm = OpenAIClient()

    def detect_language(self, query: str) -> str:
        """
        Mặc định ưu tiên tiếng Việt.
        Nếu query có dấu tiếng Việt hoặc từ khóa tiếng Việt -> vi
        Ngược lại -> en
        """
        if any(ch in VIETNAMESE_CHARS for ch in query):
            return "vi"

        lowered = query.lower()
        vi_keywords = [
            "cách",
            "hướng dẫn",
            "làm sao",
            "tạo",
            "máy ảo",
            "dịch vụ",
            "vui lòng",
            "giúp tôi",
            "cho tôi",
        ]
        if any(k in lowered for k in vi_keywords):
            return "vi"

        return "en"

    def select_candidate_with_llm(self, query: str, candidates: List[dict]) -> dict:
        """
        Dùng LLM chọn 1 service phù hợp nhất từ top_k search results.
        Chỉ được chọn trong danh sách đã cung cấp.
        """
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
                    "search_score": round(float(item.get("final_score", 0.0)), 4),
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

    def build_final_answer(
        self,
        language: str,
        user_query: str,
        chosen_service: dict,
        rendered_guideline: str,
    ) -> str:
        """
        Dùng LLM viết lại hướng dẫn cho tự nhiên, dễ hiểu hơn.
        Quan trọng:
        - dựa sát vào guideline
        - không bịa thêm bước
        - giữ nguyên các link/path ảnh minh họa nếu có
        - trả lời đúng ngôn ngữ user hỏi
        """
        system_prompt = """
Bạn là chatbot hỗ trợ tra cứu hướng dẫn HigioCloud.

Yêu cầu trả lời:
- Chủ yếu hỗ trợ bằng tiếng Việt.
- Tuy nhiên, phải trả lời đúng ngôn ngữ người dùng:
  - nếu người dùng hỏi bằng tiếng Việt thì trả lời bằng tiếng Việt
  - nếu người dùng hỏi bằng tiếng Anh thì trả lời bằng tiếng Anh
- Chỉ dựa trên nội dung hướng dẫn được cung cấp.
- Không tự bịa thêm bước hoặc thông tin ngoài guideline.
- Viết lại cho tự nhiên, dễ hiểu, bớt máy móc hơn so với guideline gốc.
- Ưu tiên cách diễn đạt thân thiện, rõ ràng, thực tế.
- Không cần quá dài vì đã có hình minh họa hỗ trợ.
- Nếu trong guideline có đường dẫn ảnh như COMPUTE/VM/002/step1.png thì phải giữ nguyên nguyên văn đường dẫn đó.
- Có thể trình bày lại theo từng bước để người dùng dễ làm theo.
- Không đổi tên file ảnh, không xóa đường dẫn ảnh.
""".strip()

        if language == "vi":
            style_instruction = """
Hãy trả lời bằng tiếng Việt tự nhiên, dễ hiểu.
Có thể mở đầu ngắn gọn như:
- Mình tìm được hướng dẫn phù hợp cho bạn.
- Bạn có thể làm theo các bước sau.
""".strip()
        else:
            style_instruction = """
Answer in natural English.
Keep it concise, clear, and easy to follow.
You may start with something like:
- I found the most relevant guide for you.
- You can follow these steps.
""".strip()

        user_prompt = json.dumps(
            {
                "language": language,
                "style_instruction": style_instruction,
                "user_query": user_query,
                "service_name": chosen_service.get("service_name", ""),
                "summary": chosen_service.get("summary", ""),
                "guideline": rendered_guideline,
            },
            ensure_ascii=False,
            indent=2,
        )

        answer = self.llm.chat(system_prompt=system_prompt, user_prompt=user_prompt)
        return answer.strip()

    def answer(self, query: str, top_k: int = 10) -> Dict[str, Any]:
        query = (query or "").strip()

        if not query:
            return {
                "ok": False,
                "message": "Vui lòng nhập câu hỏi." ,
            }

        language = self.detect_language(query)

        # Step 1: retrieval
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

        # Step 2: LLM chọn candidate tốt nhất trong top_k
        selection = self.select_candidate_with_llm(query, candidates)
        chosen_service_id = selection.get("chosen_service_id", "")
        chosen_service = get_service_by_id(self.services_df, chosen_service_id)

        if not chosen_service:
            chosen_service = candidates[0]

        # Step 3: replace placeholder ảnh thành relative_path
        rendered_guideline, image_items = replace_asset_placeholders(
            guideline=str(chosen_service.get("guideline", "")),
            assets_df=self.assets_df,
            include_marker=False,
        )

        # Step 4: LLM viết lại câu trả lời tự nhiên hơn
        answer_text = self.build_final_answer(
            language=language,
            user_query=query,
            chosen_service=chosen_service,
            rendered_guideline=rendered_guideline,
        )

        # Top suggestions để debug / fallback nếu cần
        suggestions = [
            {
                "service_id": c.get("service_id", ""),
                "service_name": c.get("service_name", ""),
                "summary": c.get("summary", ""),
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