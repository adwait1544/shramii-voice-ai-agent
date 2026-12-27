from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from src.state import AgentState
from src.schemas import RepairDetails
from src.rag.retriever import query_faq
from src.db.mongo import save_extracted_json

load_dotenv()

llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
structured_llm = llm.with_structured_output(RepairDetails)


def detail_agent_node(state: AgentState) -> AgentState:
    """Node 2: Extract structured JSON from Hindi/English text and run RAG if needed."""
    customer_id = state["customer_id"]
    customer_text = state.get("customer_text", "") or ""
    needs_human = False
    rag_answer = None

    prompt = (
        "You are an extraction assistant for a home appliance repair service. "
        "The customer may speak in English, Hindi, or Hinglish. "
        "Extract the structured details accurately.\n"
        f"Customer's earlier requested slot: {state.get('requested_slot')}\n"
        f"Customer message: \"{customer_text}\""
    )

    extracted: RepairDetails = structured_llm.invoke(prompt)
    extracted_dict = extracted.model_dump()

    # Save extracted JSON to MongoDB
    save_extracted_json(customer_id, extracted_dict, customer_text)

    # Check if customer asked a question for RAG
    if extracted.question_for_rag:
        rag_result = query_faq(extracted.question_for_rag)
        rag_answer = rag_result["answer"]
        if not rag_result["found"]:
            needs_human = True

    # Flag urgent safety hazards or ambiguous time slots for human handoff
    if extracted.is_urgent_safety_hazard:
        needs_human = True
    if extracted.preferred_time_slot == "unclear":
        needs_human = True

    return {
        **state,
        "extracted_details": extracted_dict,
        "rag_answer": rag_answer,
        "needs_human": needs_human,
    }