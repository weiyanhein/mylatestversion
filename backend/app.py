# # backend/app.py
import os
import shutil
import uuid
import json
import base64
from typing import Dict, Any, List, Optional
from contextlib import asynccontextmanager

# my login system import
from pydantic import BaseModel, EmailStr
from backend.database import user_collection
import hashlib
import random
import string
import smtplib
from email.mime.text import MIMEText
from typing import Literal
from passlib.context import CryptContext
# my login system import end


from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Request, Header
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage

from langgraph.graph import StateGraph, END

from backend.config import Config
from backend.logger_config import logger
from backend.models import ChatbotState, ChatRequest, ChatResponse, SkinAnalysisResult, RecommendedProductForAPI, CameraCaptureRequest,UserSignUpLogin,UserSignUpRegister,OAuthLogin,UpdateProfileModel,ForgotPasswordRequest,UpdatePasswordRequest

from backend.agents.resources import init_chatbot_resources_for_fastapi_startup, resources_instance
from backend.agents.general_conversation import general_conversation_agent
from backend.agents.product_recommender import product_recommendation_agent
from backend.agents.knowledge_base_query import query_knowledge_base_agent
from backend.agents.intent_classifier import classify_intent_agent
from backend.agents.skin_analyzer import skin_analysis_agent
from backend.agents.product_comparison import product_comparison_agent
from backend.utils.skin_analyzer import SkinAnalyzer
from backend.products_api import router as products_router
from fastapi.staticfiles import StaticFiles

# --- FastAPI Application Setup ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("FastAPI app starting up...")
    await init_chatbot_resources_for_fastapi_startup()
    logger.info("Chatbot resources initialized.")
    app.chatbot_graph = create_langgraph_workflow()
    logger.info("LangGraph workflow compiled.")
    yield
    logger.info("FastAPI app shutting down...")
    resources_instance.close_resources()
    logger.info("Chatbot resources closed.")
    logger.info("FastAPI app shut down.")

# Define the FastAPI app only once here, including all configurations
app = FastAPI(
    title="Skincare Chatbot API",
    description="An AI-powered chatbot for skincare recommendations, advice, and skin analysis.",
    version="1.0.0",
    lifespan=lifespan
)
app.include_router(products_router)
app.mount(
    "/api/product-images",
    StaticFiles(directory="C:/Users/WaiYanHein/Desktop/chatbot/backend/static/product_images"),
    name="product-images"
)



origins = [
    "http://localhost",
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    app.mount("/static/product_images", StaticFiles(directory=Config.STATIC_PRODUCT_IMAGES_DIR), name="static_product_images")
    logger.info(f"Serving static product images from '{Config.STATIC_PRODUCT_IMAGES_DIR}' at '/static/product_images'")
except Exception as e:
    logger.error(f"Failed to mount static files directory '{Config.STATIC_PRODUCT_IMAGES_DIR}': {e}", exc_info=True)



# --- LangGraph Workflow Definition ---
def create_langgraph_workflow():
    logger.info("Creating LangGraph workflow...")
    graph_state = ChatbotState
    workflow = StateGraph(graph_state)
    workflow.add_node("classify_intent_node", lambda state: classify_intent_agent(state, resources_instance))
    workflow.add_node("general_conversation_node", lambda state: general_conversation_agent(state, resources_instance))
    workflow.add_node("product_recommendation_node", lambda state: product_recommendation_agent(state, resources_instance))
    workflow.add_node("query_knowledge_base_node", lambda state: query_knowledge_base_agent(state, resources_instance))
    workflow.add_node("skin_analysis_node", lambda state: skin_analysis_agent(state, resources_instance))
    workflow.add_node("product_comparison_node", lambda state: product_comparison_agent(state, resources_instance))
    workflow.set_entry_point("classify_intent_node")
    workflow.add_conditional_edges(
        "classify_intent_node",
        lambda state: state['next_node'],
        {
            "general_conversation_agent": "general_conversation_node",
            "product_recommendation_agent": "product_recommendation_node",
            "query_knowledge_base_agent": "query_knowledge_base_node",
            "skin_analysis_agent": "skin_analysis_node",
            "product_comparison_agent": "product_comparison_node",
        }
    )
    workflow.add_edge("general_conversation_node", END)
    workflow.add_edge("product_recommendation_node", END)
    workflow.add_edge("query_knowledge_base_node", END)
    workflow.add_edge("skin_analysis_node", END)
    workflow.add_edge("product_comparison_node", END)
    compiled_graph = workflow.compile()
    logger.info("LangGraph workflow compiled successfully.")
    return compiled_graph

def convert_lc_history_to_api_history(lc_history: List[BaseMessage]) -> List[Dict[str, str]]:
    api_history = []
    for msg in lc_history:
        if isinstance(msg, HumanMessage):
            api_history.append({"human": msg.content})
        elif isinstance(msg, AIMessage):
            api_history.append({"ai": msg.content})
    return api_history

# --- API Endpoints ---

@app.get("/", summary="Health Check")
async def root():
    logger.info("Root endpoint hit - health check.")
    return {"message": "Skincare Chatbot API is running!"}

# --- Corrected Endpoint to Upload an Image for Skin Analysis ---
@app.post("/upload_image", response_model=ChatResponse, summary="Upload an image for skin analysis and trigger chatbot response")
async def upload_image_endpoint(
    session_id: str, 
    file: UploadFile = File(...)
):
    logger.info(f"Received image upload for session_id: {session_id}, file: {file.filename}")
    if file.content_type not in ["image/jpeg", "image/png"]:
        logger.warning(f"Invalid file type uploaded: {file.content_type}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPEG and PNG images are allowed."
        )
    if not resources_instance.skin_analyzer or not resources_instance.ollama_json_llm:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Required AI services are not available."
        )

    try:
        image_bytes = await file.read()
        skin_analysis_result_text = resources_instance.skin_analyzer.analyze_skin_type(image_bytes)
        logger.info(f"APP_RECEIVED_SKIN_ANALYSIS_TEXT: '{skin_analysis_result_text}'")
        if "An error occurred" in skin_analysis_result_text:
            raise Exception(skin_analysis_result_text)

        logger.info("Parsing skin analysis result into a structured format using LLM.")
        prompt = f"""
        You are a highly skilled data parser. You have received the following skin analysis text:
        "{skin_analysis_result_text}"

        Extract the skin type, any detected concerns, and general recommendations from the text.
        Your output MUST be a single JSON object with the following keys:
        - "skin_type": (str) The detected skin type (e.g., "Normal", "Oily", "Dry", "Combination").
        - "concerns": (list[str]) A list of any detected skin concerns (e.g., "Acne", "Redness", "Fine lines").
        - "recommendations": (str) A brief summary of the general recommendations.
        """
        llm_response_object = resources_instance.ollama_json_llm.invoke(prompt)
        response_json_string = llm_response_object.content
        parsed_data = json.loads(response_json_string)
        logger.info(f"LLM_PARSED_JSON: {json.dumps(parsed_data, indent=2)}")
        logger.info(f"LLM_PARSED_SKIN_TYPE: {parsed_data.get('skin_type')}")
        logger.info(f"LLM_PARSED_CONCERNS: {parsed_data.get('concerns')}")
        skin_analysis_result_model = SkinAnalysisResult(
            skin_type=parsed_data.get("skin_type", "Unknown"),
            concerns=parsed_data.get("concerns", []),
            recommendations=parsed_data.get("recommendations", "No specific recommendations provided.")
        )

        logger.info(f"Skin analysis model for session {session_id} created: {skin_analysis_result_model.skin_type}")

        initial_state: ChatbotState = {
            "user_message": "Image analysis complete.",
            "chat_history": [],
            "intent": "skin_analysis_request_processed",
            "next_node": "skin_analysis_agent",
            "response": "",
            "product_recommendation_data": None,
            "skin_analysis_result_data": skin_analysis_result_model,
            "retrieved_docs": None,
            "comparison_products": None,
        }
        final_state = skin_analysis_agent(initial_state, resources_instance)
        response_text = final_state.get("response", "An error occurred during analysis response generation.")

        return ChatResponse(
            response=response_text,
            chat_history=[],
            product_recommendation=None,
            skin_analysis_result=skin_analysis_result_model
        )

    except Exception as e:
        logger.error(f"Error during image upload, analysis, or parsing: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during image processing: {e}"
        )




@app.post("/chat", response_model=ChatResponse, summary="Send a chat message to the chatbot")
async def chat_endpoint(request: ChatRequest):
    try:
        logger.info(f"Received chat request: User message='{request.user_message}'")

        lc_chat_history: List[BaseMessage] = []
        if request.chat_history:
            for msg_dict in request.chat_history:
                if "human" in msg_dict:
                    lc_chat_history.append(HumanMessage(content=msg_dict["human"]))
                elif "ai" in msg_dict:
                    lc_chat_history.append(AIMessage(content=msg_dict["ai"]))

        initial_state: ChatbotState = {
            "user_message": request.user_message,
            "chat_history": lc_chat_history,
            "intent": "unclassified",
            "next_node": "",
            "response": "",
            "product_recommendation_data": None,
            "skin_analysis_result_data": None,
            "retrieved_docs": None,
            "comparison_products": None,
        }

        logger.debug("Invoking LangGraph with initial state.")
        final_state: ChatbotState = await app.chatbot_graph.ainvoke(initial_state)
        logger.debug(f"LangGraph execution finished. Final state: {final_state}")

        response_text = final_state.get("response", "I'm sorry, I couldn't process your request fully. Please try again.")

        updated_lc_chat_history = lc_chat_history + [
            HumanMessage(content=request.user_message),
            AIMessage(content=response_text)
        ]
        api_chat_history = convert_lc_history_to_api_history(updated_lc_chat_history)

        api_product_recommendations = final_state.get("product_recommendation_data")
        api_skin_analysis_result = final_state.get("skin_analysis_result_data")

        return ChatResponse(
            response=response_text,
            chat_history=api_chat_history,
            product_recommendation=api_product_recommendations,
            skin_analysis_result=api_skin_analysis_result
        )

    except Exception as e:
        logger.error(f"Error during chat processing: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An internal error occurred: {e}"
        )

@app.post("/capture_image", response_model=ChatResponse, summary="Capture an image from a camera for skin analysis")
async def capture_image_endpoint(request: CameraCaptureRequest):
    logger.info(f"Received camera capture for session_id: {request.session_id}")
    if not resources_instance.skin_analyzer or not resources_instance.ollama_json_llm:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Required AI services are not available."
        )

    try:
        image_data_base64 = request.image_data
        if ';base64,' in image_data_base64:
            header, image_data_base64 = image_data_base64.split(';base64,')

        image_bytes = base64.b64decode(image_data_base64)

        skin_analysis_result_text = resources_instance.skin_analyzer.analyze_skin_type(image_bytes)
        logger.info(f"APP_RECEIVED_SKIN_ANALYSIS_TEXT: '{skin_analysis_result_text}'")
        if "An error occurred" in skin_analysis_result_text:
            raise Exception(skin_analysis_result_text)

        logger.info("Parsing skin analysis result into a structured format using LLM.")
        prompt = f"""
        You are a highly skilled data parser. You have received the following skin analysis text:
        "{skin_analysis_result_text}"

        Extract the skin type, any detected concerns, and general recommendations from the text.
        Your output MUST be a single JSON object with the following keys:
        - "skin_type": (str) The detected skin type (e.g., "Normal", "Oily", "Dry", "Combination").
        - "concerns": (list[str]) A list of any detected skin concerns (e.g., "Acne", "Redness", "Fine lines").
        - "recommendations": (str) A brief summary of the general recommendations.
        """
        llm_response_object = resources_instance.ollama_json_llm.invoke(prompt)
        response_json_string = llm_response_object.content
        parsed_data = json.loads(response_json_string)

        logger.info(f"LLM_PARSED_JSON: {json.dumps(parsed_data, indent=2)}")
        logger.info(f"LLM_PARSED_SKIN_TYPE: {parsed_data.get('skin_type')}")
        logger.info(f"LLM_PARSED_CONCERNS: {parsed_data.get('concerns')}")

        skin_analysis_result_model = SkinAnalysisResult(
            skin_type=parsed_data.get("skin_type", "Unknown"),
            concerns=parsed_data.get("concerns", []),
            recommendations=parsed_data.get("recommendations", "No specific recommendations provided.")
        )

        logger.info(f"Skin analysis model for session {request.session_id} created: {skin_analysis_result_model.skin_type}")

        initial_state: ChatbotState = {
            "user_message": "Image analysis complete.",
            "chat_history": [],
            "intent": "skin_analysis_request_processed",
            "next_node": "skin_analysis_agent",
            "response": "",
            "product_recommendation_data": None,
            "skin_analysis_result_data": skin_analysis_result_model,
            "retrieved_docs": None,
            "comparison_products": None,
        }
        final_state = skin_analysis_agent(initial_state, resources_instance)
        response_text = final_state.get("response", "An error occurred during analysis response generation.")

        return ChatResponse(
            response=response_text,
            chat_history=[],
            product_recommendation=None,
            skin_analysis_result=skin_analysis_result_model
        )

    except Exception as e:
        logger.error(f"Error during camera capture, analysis, or parsing: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during image processing: {e}"
        )




# Password hashing
def hash_password(password: str):
    return hashlib.sha256(password.encode()).hexdigest()

# Generate random password
def generate_random_password(length=10):
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

# Simulated email sender (Replace this with real SMTP settings)
def send_email(to_email: str, new_password: str):
    print(f"Simulating sending email to {to_email} with new password: {new_password}")
    # Uncomment and configure this part if you want real email sending
    """
    msg = MIMEText(f"Your new password is: {new_password}")
    msg['Subject'] = 'Password Reset'
    msg['From'] = 'your@email.com'
    msg['To'] = to_email

    with smtplib.SMTP('smtp.example.com', 587) as server:
        server.starttls()
        server.login('your@email.com', 'yourpassword')
        server.send_message(msg)
    """



@app.post("/usersignupregister")
def user_signupregrister(user: UserSignUpRegister):
    if user.password != user.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    if user_collection.find_one({"email": user.email}):
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed_pw = hash_password(user.password)
    user_data = {
        "name": user.name,
        "age": user.age,
        "gender": user.gender,
        "email": user.email,
        "password": hashed_pw,
        "secret":user.secret,
        "auth_type": "email"
    }
    user_collection.insert_one(user_data)
    return {"message": "User registered successfully"}


@app.post("/usersignuplogin")
def user_signuplogin(user: UserSignUpLogin):
    found_user = user_collection.find_one({"email": user.email})
    if not found_user:
        raise HTTPException(status_code=404, detail="User not found")

    if found_user["auth_type"] != "email":
        raise HTTPException(status_code=400, detail="Use correct login method")

    if found_user["password"] != hash_password(user.password):
        raise HTTPException(status_code=401, detail="Incorrect password")

  
    return {
        "message": "Login successful",
        "user": {
            "name": found_user["name"],
            "age": found_user["age"],
            "gender": found_user["gender"],
            "email": found_user["email"]
        }
    }


@app.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest):
    user = user_collection.find_one({"email": data.email, "secret": data.secret})
    if not user:
        raise HTTPException(status_code=404, detail="Incorrect email or secret answer")

    return {"message": "Verification successful"}


@app.put("/update-password")
def update_password(data: UpdatePasswordRequest):
    hashed_pw = hash_password(data.new_password)

    result = user_collection.update_one(
        {"email": data.email},
        {"$set": {"password": hashed_pw}}
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")

    return {"message": "Password updated successfully"}

@app.post("/oauth-auth")
def oauth_auth(data: OAuthLogin):
    hashed_token = hash_password(data.password)
    existing_user = user_collection.find_one({"email": data.email})

    if existing_user:
        # ✅ Check for mismatched provider
        if existing_user.get("auth_type") != data.provider:
            user_collection.update_one(
                {"email": data.email},
                {"$set": {
                    "auth_type": data.provider,
                    "provider_token": hashed_token
                }}
            )
        else:
            if existing_user.get("provider_token") != hashed_token:
                raise HTTPException(status_code=401, detail="Invalid token")

       
        updated_user = user_collection.find_one({"email": data.email})
        return {
            "message": f"Login successful with {data.provider}",
            "user": {
                "name": updated_user.get("name", ""),
                "age": updated_user.get("age", ""),
                "gender": updated_user.get("gender", ""),
                "email": updated_user["email"]
            }
        }

 
    new_user = {
        "email": data.email,
        "auth_type": data.provider,
        "provider_token": hashed_token,
        "name": "",
        "age": "",
        "gender": "",
       
    }

    user_collection.insert_one(new_user)

    return {
        "message": f"User registered and logged in with {data.provider}",
        "user": {
            "name": "",
            "age": "",
            "gender": "",
            "email": new_user["email"]
        }
    }

@app.put("/update-profile")
def update_profile(data: UpdateProfileModel):
    result = user_collection.update_one(
        {"email": data.email},
        {"$set": {
            "name": data.name,
            "age": data.age,
            "gender": data.gender
        }}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {"message": "Profile updated successfully"}
