from app.assistant.guide_chat import GuideChatService

def main() -> None:
    assistant = GuideChatService()
    print("HigioCloud Guide Assistant CLI")
    print("Type 'exit' to quit.\n")

    while True:
        query = input("You: ").strip()
        if query.lower() in {"exit", "quit"}:
            break

        result = assistant.answer(query)
        print("\nAssistant:")
        if result.get("ok"):
            print(result["answer"])
            print(f"\nMatched service: {result.get('matched_service_name')} ({result.get('matched_service_id')})")
            if result.get("images"):
                print("\nImages:")
                for item in result["images"]:
                    print(f"- {item['relative_path']} | exists={item['exists']}")
        else:
            print(result.get("message", "Unknown error"))
            for sug in result.get("suggestions", []):
                print(f"- {sug['service_name']} ({sug['service_id']}) score={sug['score']}")
        print()


if __name__ == "__main__":
    main()