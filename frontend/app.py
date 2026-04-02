import streamlit as st
import requests

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="Java RAG Assistant",
    layout="wide"
)

# ---------------- CSS ----------------
st.markdown("""
<style>
.stApp {
    background-color: #f5f7fb;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
}

.card {
    background-color: white;
    padding: 20px;
    border-radius: 12px;
    box-shadow: 0px 4px 12px rgba(0,0,0,0.05);
    margin-bottom: 15px;
}
</style>
""", unsafe_allow_html=True)

# ---------------- HEADER ----------------
st.markdown(
    "<h1 style='text-align:center;'>Java RAG Assistant</h1>",
    unsafe_allow_html=True
)

st.markdown(
    "<p style='text-align:center; color:#666;'>Ask questions about your Java course videos</p>",
    unsafe_allow_html=True
)

# ---------------- INPUT ----------------
col1, col2, col3 = st.columns([1, 2, 1])

with col2:
    question = st.text_input(
        "Enter your question:",
        placeholder="e.g. What is method overloading?"
    )

    ask = st.button("Ask", use_container_width=True)

# ---------------- ACTION ----------------
if ask:

    if question.strip() == "":
        st.warning("Please enter a question")
    else:
        with st.spinner("Thinking..."):

            try:
                response = requests.post(
                    "http://127.0.0.1:8000/ask",
                    json={"question": question}
                )

                data = response.json()

                st.divider()

                # ---------------- ANSWER ----------------
                st.markdown("### Answer")

                st.markdown(
                    f"""
                    <div class="card" style="border-left:5px solid #4CAF50;">
                        <p style="font-size:17px; line-height:1.7;">
                            {data["answer"]}
                        </p>
                    </div>
                """,
                unsafe_allow_html=True
        )

                # ---------------- REFERENCES ----------------
                st.markdown("### References")

                for ref in data["references"]:
    
                    timestamp = ref["timestamp"]

                st.markdown(
                    f"""
                    <div class="card">
                        <b>Video {ref['video']}</b> — {ref['title']}<br>
                        <span style="color:#555;">▶ Watch at {timestamp}</span>
                    </div>
                    """,
                    unsafe_allow_html=True
            )

            except:
                st.error("Backend not running. Start FastAPI.")