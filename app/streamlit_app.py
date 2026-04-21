import re
import streamlit as st

from assistant.guide_chat import GuideChatService

st.set_page_config(page_title="HigioCloud Guide Assistant", layout="wide")
st.title("HigioCloud Guide Assistant")
st.caption("Tra cứu hướng dẫn HigioCloud bằng tiếng Việt / English")


def render_mixed_content(content: str, images: list[dict]) -> None:
    image_map = {}
    for item in images:
        image_map[item["relative_path"]] = item

    lines = content.splitlines()
    text_buffer = []

    # Hỗ trợ các dạng:
    # - COMPUTE/VM/001/step1.png | exists=True
    # COMPUTE/VM/001/step1.png | exists=True
    # (COMPUTE/VM/001/step1.png | exists=True)
    image_line_pattern = re.compile(
        r"^\s*\(?-?\s*([A-Za-z0-9_\-./]+)\s+\|\s+exists=(True|False)\)?\s*$"
    )

    def flush_text_buffer():
        nonlocal text_buffer
        if text_buffer:
            block = "\n".join(text_buffer).strip()
            if block:
                st.markdown(block)
            text_buffer = []

    for line in lines:
        match = image_line_pattern.match(line)
        if match:
            flush_text_buffer()

            relative_path = match.group(1).strip()
            exists = match.group(2) == "True"

            image_item = image_map.get(relative_path)

            if image_item and exists and image_item.get("absolute_path"):
                st.image(image_item["absolute_path"], caption=relative_path)
            else:
                st.caption(f"Missing file: {relative_path}")
        else:
            text_buffer.append(line)

    flush_text_buffer()


if "assistant" not in st.session_state:
    st.session_state.assistant = GuideChatService()

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant":
            render_mixed_content(msg["content"], msg.get("images", []))
        else:
            st.markdown(msg["content"])

query = st.chat_input("Nhập câu hỏi của bạn...")

if query:
    st.session_state.messages.append({"role": "user", "content": query})

    with st.chat_message("user"):
        st.markdown(query)

    result = st.session_state.assistant.answer(query)

    if result.get("ok"):
        assistant_content = result["rendered"]
        assistant_images = result.get("images", [])
    else:
        assistant_content = result.get("message", "Unknown error")
        suggestions = result.get("suggestions", [])
        if suggestions:
            assistant_content += "\n\nGợi ý gần nhất:\n"
            for s in suggestions:
                assistant_content += f"- {s['service_name']} ({s['service_id']})\n"
        assistant_images = []

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": assistant_content,
            "images": assistant_images,
        }
    )

    with st.chat_message("assistant"):
        render_mixed_content(assistant_content, assistant_images)