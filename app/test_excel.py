from assistant.guide_chat import GuideChatService

chatbot = GuideChatService()

query = "cách tạo máy ảo từ template"
result = chatbot.answer(query, top_k=10)

print("=" * 80)
print("OK:", result["ok"])
print("LANGUAGE:", result.get("language"))
print("MATCHED SERVICE:", result.get("matched_service_name"))
print("SERVICE ID:", result.get("matched_service_id"))
print("SELECTION REASON:", result.get("selection_reason"))
print("=" * 80)
print("RENDERED:")
print(result.get("rendered"))
print("=" * 80)
print("IMAGES:")
for item in result.get("images", []):
    print(item["relative_path"])