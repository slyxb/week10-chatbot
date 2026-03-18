import streamlit as st
import requests
import json
import os
import time

st.set_page_config(page_title="My AI Chat", layout="wide")

# ===== Initialize chats =====
if "chats" not in st.session_state:
    st.session_state.chats = {}

    if os.path.exists("chats"):
        for file in os.listdir("chats"):
            if file.endswith(".json"):
                chat_name = file.replace(".json", "")
                with open(f"chats/{file}", "r") as f:
                    st.session_state.chats[chat_name] = json.load(f)

    if not st.session_state.chats:
        st.session_state.chats = {"Chat 1": []}

    st.session_state.current_chat = list(st.session_state.chats.keys())[0]

# ===== Initialize memory =====
if "memory" not in st.session_state:
    try:
        with open("memory.json", "r") as f:
            st.session_state.memory = json.load(f)
    except:
        st.session_state.memory = {}

# Current messages
messages = st.session_state.chats[st.session_state.current_chat]

# ===== UI =====
st.title("My AI Chat")

# ===== Sidebar =====
with st.sidebar:
    st.title("Chats")

    # Create new chat
    if st.button("New Chat"):
        new_chat_name = f"Chat {len(st.session_state.chats) + 1}"
        st.session_state.chats[new_chat_name] = []
        st.session_state.current_chat = new_chat_name

    # Chat list + delete
    for chat_name in list(st.session_state.chats.keys()):
        col1, col2 = st.columns([4, 1])

        if chat_name == st.session_state.current_chat:
            col1.markdown(f"**👉 {chat_name}**")
        else:
            if col1.button(chat_name):
                st.session_state.current_chat = chat_name

        if col2.button("❌", key=f"delete_{chat_name}"):
            del st.session_state.chats[chat_name]

            if st.session_state.current_chat == chat_name:
                if st.session_state.chats:
                    st.session_state.current_chat = list(st.session_state.chats.keys())[0]
                else:
                    st.session_state.chats = {"Chat 1": []}
                    st.session_state.current_chat = "Chat 1"

    # ===== Memory Section =====
    st.markdown("---")
    st.subheader("Memory")

    if st.button("Clear Memory"):
        st.session_state.memory = {}
        with open("memory.json", "w") as f:
            json.dump({}, f)

    for key, value in st.session_state.memory.items():
        st.write(f"{key}: {value}")

# ===== Display chat =====
for msg in messages:
    st.chat_message(msg["role"]).write(msg["content"])

# ===== Input =====
user_input = st.chat_input("Type a message...")

# ===== API =====
if "HF_TOKEN" not in st.secrets:
    st.error("Missing Hugging Face token")
    st.stop()

hf_token = st.secrets["HF_TOKEN"]

url = "https://router.huggingface.co/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {hf_token}"
}

# ===== Chat Logic =====
if user_input:
    messages.append({"role": "user", "content": user_input})
    st.chat_message("user").write(user_input)

    # ===== Inject memory into system prompt (IMPORTANT) =====
    memory_context = ""
    if st.session_state.memory:
        memory_context = "User info:\n"
        for k, v in st.session_state.memory.items():
            memory_context += f"{k}: {v}\n"

    payload = {
        "model": "meta-llama/Llama-3.2-1B-Instruct",
        "messages": [
            {"role": "system", "content": memory_context}
        ] + messages,
        "max_tokens": 200
    }

    response = requests.post(url, headers=headers, json=payload)
    data = response.json()

    if "choices" in data:
        reply = data["choices"][0]["message"]["content"]

        # ===== Typing effect =====
        full_text = ""
        placeholder = st.chat_message("assistant").empty()

        for char in reply:
            full_text += char
            placeholder.write(full_text)
            time.sleep(0.02)

        messages.append({"role": "assistant", "content": full_text})

        # ===== Save chat =====
        with open(f"chats/{st.session_state.current_chat}.json", "w") as f:
            json.dump(messages, f)

        # ===== Extract memory =====
        memory_prompt = f"""
Extract useful personal information from this message.
Return JSON only.

Message: "{user_input}"

Examples:
{{"name": "Tom"}}
{{"likes": "basketball"}}

If nothing useful, return {{}}
"""

        memory_payload = {
            "model": "meta-llama/Llama-3.2-1B-Instruct",
            "messages": [
                {"role": "user", "content": memory_prompt}
            ],
            "max_tokens": 100
        }

        memory_response = requests.post(url, headers=headers, json=memory_payload)
        memory_data = memory_response.json()

        try:
            memory_reply = memory_data["choices"][0]["message"]["content"]
            extracted = json.loads(memory_reply)

            if isinstance(extracted, dict):
                st.session_state.memory.update(extracted)

                with open("memory.json", "w") as f:
                    json.dump(st.session_state.memory, f)

        except:
            pass

    else:
        st.write(data)