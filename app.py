import os
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from langchain_embeddings import OpenAIEmbeddings
from langchain.chat_models import ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain.text_splitter import RecursiveCharacterTextSplitter
from PyPDF2 import PdfReader

load_dotenv()

app = Flask(_name_)
app.config["UPLOAD_FOLDER"] = "uploads"

os.makedirs("uploads", exist_ok=True)

conversation_memory = []  # Stores chat history
vector_store = None        # Stores PDF knowledge


def load_pdf_to_vectorstore(pdf_path):
    global vector_store
    
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text()

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = splitter.split_text(text)

    embeddings = OpenAIEmbeddings()
    vector_store = FAISS.from_texts(chunks, embeddings)


def get_pdf_answer(question):
    if vector_store is None:
        return None
    
    docs = vector_store.similarity_search(question, k=2)
    content = "\n\n".join([d.page_content for d in docs])

    llm = ChatOpenAI(model="gpt-3.5-turbo")
    prompt = f"Use ONLY the following PDF text to answer:\n\n{content}\n\nQuestion: {question}"
    response = llm.predict(prompt)
    return response


def chatgpt_answer(question):
    llm = ChatOpenAI(model="gpt-3.5-turbo")

    context = ""
    if conversation_memory:
        context = "\n".join(conversation_memory[-5:])  # last 5 messages
    
    prompt = f"""
You are StudyMate, a friendly AI.
Use past chats to improve response:

Conversation:
{context}

Current Question: {question}
Answer helpfully:
"""
    answer = llm.predict(prompt)
    conversation_memory.append(f"User: {question}")
    conversation_memory.append(f"Bot: {answer}")
    return answer


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_pdf():
    file = request.files["pdf"]
    path = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
    file.save(path)
    load_pdf_to_vectorstore(path)
    return "PDF Uploaded Successfully"


@app.route("/ask", methods=["POST"])
def ask_question():
    data = request.json
    question = data["question"]

    pdf_ans = get_pdf_answer(question)

    if pdf_ans and "I don't know" not in pdf_ans:
        answer = pdf_ans
    else:
        answer = chatgpt_answer(question)

    return jsonify({"answer": answer})


if _name_ == "_main_":
    app.run(debug=True)