import time
import json
from openai import OpenAI
from config import Config, MODEL_PRICING, DEFAULT_MODEL
from utils.logger import setup_logger

logger = setup_logger()

class MaasClient:
    def __init__(self):
        self.api_key = Config.MAAS_API_KEY
        self.url = Config.MAAS_BASE_URL
        self.client = OpenAI(api_key=self.api_key, base_url=self.url)

    def generate(self, system, context, question, model=DEFAULT_MODEL, thinking=False):
        """Non-streaming generate."""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}\nAnswer:"}
        ]

        start_time = time.time()
        logger.info(f"🚀 MaaS call: model={model}, thinking={thinking}, query_len={len(question)}")

        try:
            extra_body = {}
            if thinking:
                extra_body["thinking"] = {"type": "enabled"}
                
            response = self.client.chat.completions.create(
                model=model,
                messages=messages,
                extra_body=extra_body if extra_body else None
            )

            latency = time.time() - start_time
            choice = response.choices[0]
            answer = choice.message.content
            
            thinking_text = getattr(choice.message, 'reasoning_content', None)
            if not thinking_text:
                thinking_text = getattr(choice.message, 'thinking_content', None)
            if not thinking_text:
                thinking_text = getattr(choice.message, 'thinking', None)
            if not thinking_text and hasattr(choice.message, 'model_extra') and choice.message.model_extra:
                thinking_text = (choice.message.model_extra.get('reasoning_content') or 
                                 choice.message.model_extra.get('thinking_content') or 
                                 choice.message.model_extra.get('thinking'))

            usage_dict = {}
            if response.usage:
                usage_dict = response.usage.model_dump()
            
            pricing = MODEL_PRICING.get(model, {"input": 0.0, "output": 0.0})
            input_cost = (usage_dict.get('prompt_tokens', 0) / 1000) * pricing["input"]
            output_cost = (usage_dict.get('completion_tokens', 0) / 1000) * pricing["output"]
            total_cost = input_cost + output_cost

            logger.info(f"✅ MaaS response: model={model}, tokens=in:{usage_dict.get('prompt_tokens')} out:{usage_dict.get('completion_tokens')}, cost=${total_cost:.6f}, latency={latency:.2f}s")

            return {
                "answer": answer,
                "thinking": thinking_text,
                "usage": usage_dict,
                "cost_usd": total_cost,
                "latency_s": latency,
                "model": model
            }
        except Exception as e:
            latency = time.time() - start_time
            logger.error(f"❌ MaaS request failed: {str(e)}, latency={latency:.2f}s")
            raise

    def generate_stream(self, system, context, question, model=DEFAULT_MODEL, thinking=False):
        """
        Generator that yields SSE-formatted strings in real time.
        Events: 'thinking_delta', 'content_delta', 'done' (with usage).
        """
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}\nAnswer:"}
        ]

        extra_body = {}
        if thinking:
            extra_body["thinking"] = {"type": "enabled"}

        start_time = time.time()
        logger.info(f"🚀 MaaS streaming: model={model}, thinking={thinking}, query_len={len(question)}")

        try:
            response_stream = self.client.chat.completions.create(
                model=model,
                messages=messages,
                stream=True,
                stream_options={"include_usage": True},
                extra_body=extra_body if extra_body else None
            )

            full_answer = ""
            full_thinking = ""
            usage = None

            for chunk in response_stream:
                if len(chunk.choices) > 0:
                    delta = chunk.choices[0].delta
                    
                    thinking_content = getattr(delta, 'reasoning_content', None)
                    if not thinking_content:
                        thinking_content = getattr(delta, 'thinking_content', None)
                    if not thinking_content and hasattr(delta, 'model_extra') and delta.model_extra:
                        thinking_content = (delta.model_extra.get('reasoning_content') or 
                                            delta.model_extra.get('thinking_content'))
                    
                    content = delta.content

                    if thinking_content:
                        full_thinking += thinking_content
                        yield {'event': 'thinking_delta', 'text': thinking_content}
                    if content:
                        full_answer += content
                        yield {'event': 'content_delta', 'text': content}

                if chunk.usage:
                    usage = chunk.usage.model_dump()

            latency = time.time() - start_time
            if usage:
                pricing = MODEL_PRICING.get(model, {"input": 0.0, "output": 0.0})
                input_cost = (usage.get('prompt_tokens', 0) / 1000) * pricing["input"]
                output_cost = (usage.get('completion_tokens', 0) / 1000) * pricing["output"]
                total_cost = input_cost + output_cost

                logger.info(f"✅ MaaS stream done: model={model}, tokens=in:{usage.get('prompt_tokens')} out:{usage.get('completion_tokens')}, cost=${total_cost:.6f}, latency={latency:.2f}s")

                yield {'event': 'done', 'usage': usage, 'cost_usd': total_cost, 'latency_s': latency, 'model': model}
            else:
                yield {'event': 'done', 'latency_s': latency, 'model': model, 'cost_usd': 0.0}

        except Exception as e:
            latency = time.time() - start_time
            logger.error(f"❌ MaaS stream request failed: {str(e)}")
            yield {'error': str(e)}