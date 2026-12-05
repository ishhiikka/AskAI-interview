import os
import time
import json
import requests
from .question_generator import decide_categories

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")   # ← chat endpoint
MODEL_NAME = "llama3.2:latest"
FALLBACK_MODELS = ["llama3.2:latest", "qwen2.5:latest"]
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")


class QwenInterviewer:
    def __init__(self, llm_backend="Local (Ollama)", api_key=""):
        self.messages      = []     # full conversation history
        self.start_time    = None
        self.duration_sec  = 0
        self.turn_count    = 0
        self.is_active     = False
        self.rag           = None
        self.llm_backend   = llm_backend
        self.api_key       = api_key

    def start(
        self,
        resume_parsed: dict,
        preferred_companies: list,
        preferred_roles: list,
        target_level: str,
        domain: str,
        duration_minutes: int = 20,
        past_weak_areas: list = [],
        past_covered_topics: list = [],
        interview_type: str = "Technical Round",
        selected_topics: list = [],
    ):
        from .build_system_prompt import build_interviewer_system_prompt

        # Generate custom categories based on resume parsing, target company profile, and user topics
        ordered_topics = decide_categories(
            resume_parsed=resume_parsed,
            target_level=target_level,
            preferred_companies=preferred_companies,
            interview_type=interview_type,
            selected_topics=selected_topics
        )

        system_prompt = build_interviewer_system_prompt(
            resume_parsed        = resume_parsed,
            preferred_companies  = preferred_companies,
            preferred_roles      = preferred_roles,
            target_level         = target_level,
            domain               = domain,
            duration_minutes     = duration_minutes,
            ordered_topics       = ordered_topics,
            past_weak_areas      = past_weak_areas,
            past_covered_topics  = past_covered_topics,
            interview_type       = interview_type,
        )

        # load system prompt as first message
        self.messages     = [{"role": "system", "content": system_prompt}]
        self.messages.append({"role": "user", "content": "Hello. I am ready to start the interview."})
        self.start_time   = time.time()
        self.duration_sec = duration_minutes * 60
        self.ordered_topics = ordered_topics
        self.target_level   = target_level
        self.asked_titles   = []
        self.turn_count   = 0
        self.is_active    = True
        self.target_company = preferred_companies[0] if preferred_companies else ""

        # Initialize and build RAG index
        from .rag_engine import ResumeRAG
        self.rag = ResumeRAG()
        if resume_parsed:
            self.rag.build_index(resume_parsed)

        # get opening question (streaming)
        return self._stream_response()


    def receive_answer(self, answer_text: str, current_code: str = "", code_lang: str = ""):
        if not self.is_active:
            return iter([])

        # check time before responding
        if self.is_time_up():
            return self.send_timesup()

        clean_text = answer_text.strip()
        ephemeral_hint = ""

        # Inject code state if present and modified beyond trivial starter comment
        if current_code and current_code.strip() and "Write your" not in current_code.splitlines()[0]:
            lang_label = f" ({code_lang.upper()})" if code_lang else ""
            ephemeral_hint += f"[SYSTEM INJECTION - LIVE CODE VIEW{lang_label}]: The candidate has the following code currently written in their IDE. Evaluate this code in your response if relevant to their verbal answer:\n```{code_lang}\n{current_code}\n```\n\n"

        # Auto-conclude after 5 substantive Q&A turns
        if self.turn_count >= 4 and clean_text not in ["", "no_answer", "no_answer_silence", "silence", "[SILENCE - CANDIDATE PAUSED]"]:
            self.messages.append({"role": "user", "content": answer_text})
            self.turn_count += 1
            ephemeral_hint += (
                "[FINAL TURN WRAP-UP MANDATE]: This was the candidate's final question (Turn 5 of 5). "
                "Briefly evaluate their answer in 1-2 constructive sentences, thank them warmly for interviewing with AskAI, "
                "and end with the exact phrase: \"That concludes our interview.\""
            )
            return self._stream_response(ephemeral_hint=ephemeral_hint.strip())

        # Check if candidate is silent or didn't answer
        if clean_text in ["", "no_answer", "no_answer_silence", "silence", "[SILENCE - CANDIDATE PAUSED]"]:
            self.messages.append({"role": "user", "content": "[SILENCE - CANDIDATE PAUSED]"})
            ephemeral_hint += (
                "[CANDIDATE SILENCE / HESITATION DETECTED]: The candidate has paused and seems stuck on your previous question. "
                "Do NOT change the topic or ask a new question. Using the evaluation rubric, give the candidate a brief, "
                "supportive technical hint or simplify your previous question to help them progress."
            )
            return self._stream_response(ephemeral_hint=ephemeral_hint.strip())

        if clean_text == "__REQUEST_HINT__":
            self.messages.append({"role": "user", "content": "Could you please give me a small hint for this question?"})
            ephemeral_hint += (
                "[HINT REQUESTED]: Give the candidate ONE concise, helpful conceptual nudge without spoiling the full solution, "
                "and invite them to continue answering the same question."
            )
            return self._stream_response(ephemeral_hint=ephemeral_hint.strip())

        if clean_text == "__SKIP_QUESTION__":
            self.messages.append({"role": "user", "content": "I'd like to move on to the next question, please."})
        else:
            self.messages.append({"role": "user", "content": answer_text})

        # Fetch RAG context based on what the user just said
        rag_context = ""
        if self.rag and getattr(self.rag, "resume_vectors", None) is not None:
            last_q = self.messages[-2]["content"] if len(self.messages) >= 2 else ""
            query = f"{last_q} {answer_text}"
            rag_context = self.rag.get_relevant_context(query, target_company=getattr(self, 'target_company', ''))
        if rag_context:
            ephemeral_hint += f"[SYSTEM INJECTION - KNOWLEDGE GRAPH & RUBRICS]: Use the following verified details and grading standard to ground your evaluation and formulate your next probing question:\n{rag_context}\n\n"

        # Dynamic question rotation across topics ensuring 100% variety and no repeats
        import os, random
        qbank_path = os.path.join(os.path.dirname(__file__), "..", "database", "question_bank.json")
        if os.path.exists(qbank_path) and hasattr(self, "ordered_topics") and self.ordered_topics:
            try:
                with open(qbank_path, "r", encoding="utf-8") as f:
                    qbank = json.load(f)

                topic_idx = self.turn_count % len(self.ordered_topics)
                topic = self.ordered_topics[topic_idx]
                lookup_key = topic
                level_lower = getattr(self, 'target_level', '').lower()
                if topic == "dsa":
                    if "easy" in level_lower: lookup_key = "dsa_easy"
                    elif "hard" in level_lower: lookup_key = "dsa_hard"
                    else: lookup_key = "dsa_medium"

                candidates = qbank.get(lookup_key, qbank.get(topic, []))
                unasked = [c for c in candidates if c.get("title") not in getattr(self, "asked_titles", [])]
                if not unasked:
                    unasked = candidates

                if unasked:
                    chosen = random.choice(unasked)
                    if not hasattr(self, "asked_titles"): self.asked_titles = []
                    self.asked_titles.append(chosen.get("title"))
                    ephemeral_hint += (
                        f"[NEXT TOPIC & DISTINCT QUESTION MANDATE]:\n"
                        f"1. Acknowledge and briefly evaluate the candidate's previous response in 1 concise sentence.\n"
                        f"2. Transition smoothly to Topic '{topic.upper()}'.\n"
                        f"3. Administer this exact distinct question: \"{chosen['problem_statement']}\"\n"
                        f"4. Grading criteria & hints: {chosen['optimal_solution_hints']}\n"
                        f"5. MANDATORY: Do NOT repeat any previous question."
                    )
            except Exception as e:
                print(f"[QUESTION SELECTOR ERROR] {e}")

        self.turn_count += 1
        return self._stream_response(ephemeral_hint=ephemeral_hint.strip())


    def send_timesup(self):
        self.messages.append({
            "role": "user",
            "content": "TIME'S UP"
        })
        return self._stream_response()


    def _stream_response(self, ephemeral_hint: str = ""):
        messages_payload = list(self.messages)
        if ephemeral_hint:
            messages_payload.append({"role": "system", "content": ephemeral_hint})

        full_response = ""

        # Use Cloud API directly if selected
        if self.llm_backend == "Cloud API (Groq)":
            import os
            api_key = self.api_key or os.environ.get("GROQ_API_KEY")
            if not api_key:
                yield "I'm sorry, you selected Cloud API but no Groq API Key was provided."
                return
            
            try:
                fb_response = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    json={"model": GROQ_MODEL, "messages": messages_payload, "stream": True, "temperature": 0.7},
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    stream=True, timeout=30
                )
                fb_response.raise_for_status()
                
                in_think = False
                buffer = ""
                
                for line in fb_response.iter_lines():
                    if line:
                        decoded = line.decode('utf-8')
                        if decoded.startswith("data: "):
                            data_str = decoded[6:]
                            if data_str.strip() == "[DONE]": break
                            try:
                                token = json.loads(data_str)["choices"][0].get("delta", {}).get("content", "")
                                if token:
                                    full_response += token
                                    buffer += token
                                    
                                    # Very naive stripping (assuming <think> is mostly whole tokens, or we just accumulate)
                                    # Actually, let's just do a proper streaming string replace
                                    
                                    while buffer:
                                        if not in_think:
                                            start = buffer.find("<think>")
                                            if start != -1:
                                                yield buffer[:start]
                                                yield "<THINKING>"
                                                buffer = buffer[start+7:]
                                                in_think = True
                                            else:
                                                # Check for partial match at end
                                                partial = False
                                                for i in range(1, 7):
                                                    if buffer.endswith("<think>"[:i]):
                                                        yield buffer[:-i]
                                                        buffer = buffer[-i:]
                                                        partial = True
                                                        break
                                                if not partial:
                                                    yield buffer
                                                    buffer = ""
                                                    
                                        else:
                                            end = buffer.find("</think>")
                                            if end != -1:
                                                buffer = buffer[end+8:]
                                                in_think = False
                                            else:
                                                partial = False
                                                for i in range(1, 8):
                                                    if buffer.endswith("</think>"[:i]):
                                                        buffer = buffer[-i:]
                                                        partial = True
                                                        break
                                                if not partial:
                                                    buffer = ""
                            except Exception: pass
            except Exception as e:
                yield f"Cloud API Error: {e}"
                return
            
            if buffer and not in_think and "<" not in buffer:
                yield buffer
            
            # Strip think tags from history to avoid polluting context
            import re as _re
            clean_response = _re.sub(r'<think>.*?</think>', '', full_response, flags=_re.DOTALL).strip()
            self.messages.append({"role": "assistant", "content": clean_response})
            if "that concludes our interview" in clean_response.lower() or self.turn_count >= 5:
                self.is_active = False
            return

        last_err = None
        response = None
        for candidate_model in FALLBACK_MODELS:
            payload = {
                "model"      : candidate_model,
                "messages"   : messages_payload,
                "stream"     : True,
                "keep_alive" : "30m",
                "options"    : {
                    "temperature": 0.7,
                    "num_ctx"    : 2048,
                }
            }
            try:
                resp = requests.post(
                    OLLAMA_URL,
                    json    = payload,
                    stream  = True,
                    timeout = 45
                )
                resp.raise_for_status()
                response = resp
                break
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout, requests.exceptions.HTTPError) as e:
                print(f"[OLLAMA WARNING] Model '{candidate_model}' failed: {e}")
                last_err = e
                response = None

        if response is not None:
            try:
                in_think = False
                buffer = ""
                for line in response.iter_lines():
                    if not line:
                        continue

                    chunk = json.loads(line)
                    token = chunk.get("message", {}).get("content", "")
                    if token:
                        full_response += token
                        buffer += token
                        
                        while buffer:
                            if not in_think:
                                start = buffer.find("<think>")
                                if start != -1:
                                    yield buffer[:start]
                                    yield "<THINKING>"
                                    buffer = buffer[start+7:]
                                    in_think = True
                                else:
                                    partial = False
                                    for i in range(1, 7):
                                        if buffer.endswith("<think>"[:i]):
                                            yield buffer[:-i]
                                            buffer = buffer[-i:]
                                            partial = True
                                            break
                                    if not partial:
                                        yield buffer
                                        buffer = ""
                            else:
                                end = buffer.find("</think>")
                                if end != -1:
                                    buffer = buffer[end+8:]
                                    in_think = False
                                else:
                                    partial = False
                                    for i in range(1, 8):
                                        if buffer.endswith("</think>"[:i]):
                                            buffer = buffer[-i:]
                                            partial = True
                                            break
                                    if not partial:
                                        buffer = ""

                    if chunk.get("done", False):
                        break
                        
                if buffer and not in_think and "<" not in buffer:
                    yield buffer
            except Exception as e:
                print(f"[OLLAMA STREAM ERROR] {e}")
                last_err = e
                response = None

        if response is None:
            import os
            api_key = self.api_key or os.environ.get("GROQ_API_KEY")
            if not api_key:
                yield f"I'm sorry, local Ollama inference failed ({last_err}) and no GROQ_API_KEY is set for fallback. Please verify Ollama is running with llama3.2:latest."
                return

            fallback_url = "https://api.groq.com/openai/v1/chat/completions"
            fallback_payload = {
                "model": GROQ_MODEL,
                "messages": messages_payload,
                "stream": True,
                "temperature": 0.7
            }
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            
            try:
                fb_response = requests.post(fallback_url, json=fallback_payload, headers=headers, stream=True, timeout=15)
                fb_response.raise_for_status()
                for line in fb_response.iter_lines():
                    if line:
                        decoded = line.decode('utf-8')
                        if decoded.startswith("data: "):
                            data_str = decoded[6:]
                            if data_str.strip() == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                token = chunk["choices"][0].get("delta", {}).get("content", "")
                                if token:
                                    full_response += token
                                    yield token
                            except json.JSONDecodeError:
                                pass
            except Exception as e:
                yield f"Fallback API Error: {e}"
                return

        # Strip think tags from history to avoid polluting context
        import re as _re
        clean_response = _re.sub(r'<think>.*?</think>', '', full_response, flags=_re.DOTALL).strip()
        
        # save full response to history
        self.messages.append({"role": "assistant", "content": clean_response})

        # check if interview concluded
        if "that concludes our interview" in clean_response.lower() or self.turn_count >= 5:
            self.is_active = False

    def truncate_last_response(self, spoken_text: str):
        """
        Called when the user interrupts the AI. 
        Replaces the AI's last fully-generated message with only what was actually spoken,
        so the LLM doesn't hallucinate that it finished its sentence.
        """
        if not self.messages or self.messages[-1]["role"] != "assistant":
            return
            
        # Append a note so the LLM knows why it was cut off
        corrected_text = spoken_text.strip()
        if not corrected_text.endswith((".", "?", "!")):
            corrected_text += "..."
        corrected_text += "\n\n[SYSTEM NOTE: THE CANDIDATE INTERRUPTED YOU MID-SENTENCE HERE. ADDRESS THEIR INTERRUPTION DIRECTLY.]"
        
        self.messages[-1]["content"] = corrected_text


    def is_time_up(self) -> bool:
        if not self.start_time:
            return False
        return (time.time() - self.start_time) >= self.duration_sec

    def elapsed_minutes(self) -> float:
        if not self.start_time:
            return 0.0
        return (time.time() - self.start_time) / 60

    def get_history(self) -> list:
        """Returns Q&A pairs for database storage without ephemeral injections."""
        qa = []
        msgs = self.messages[1:]   # skip system prompt
        for i in range(0, len(msgs) - 1, 2):
            if msgs[i]["role"] == "assistant" and msgs[i+1]["role"] == "user":
                qa.append({
                    "question": msgs[i]["content"],
                    "answer"  : msgs[i+1]["content"],
                })
        return qa