import json
from modules.llm.maas_client import MaasClient

class Agent:
    def __init__(self, maas_client: MaasClient):
        self.client = maas_client
        self.tools = {
            "send_email": self.mock_send_email,
            "search_db": self.mock_search_db,
            "generate_report": self.mock_generate_report
        }

    def mock_send_email(self, to, subject, body):
        return f"Email sent to {to}"

    def mock_search_db(self, query):
        return f"Results for {query}: [document1, document2]"

    def mock_generate_report(self, data):
        return f"Report generated with {len(data)} entries"

    def run(self, task, context=""):
        # Simple ReAct loop
        messages = [{"role": "system", "content": "You are an agent. You can use tools: send_email, search_db, generate_report. Respond with JSON: {'action': 'tool_name', 'input': {...}} or {'final_answer': 'text'}."},
                    {"role": "user", "content": f"Task: {task}\nContext: {context}"}]
        # Call MaaS with function calling? We'll simulate with structured output.
        # For brevity, we'll do one-step, but a full ReAct loop could be built.
        resp = self.client.generate(system=messages[0]['content'], context=context, question=task, model="deepseek-v3.2", thinking=False)
        # Try to parse action from answer
        answer = resp['answer']
        try:
            action_json = json.loads(answer)
            if 'action' in action_json:
                tool_name = action_json['action']
                tool_input = action_json.get('input', {})
                result = self.tools[tool_name](**tool_input)
                return f"Action result: {result}"
            else:
                return answer
        except:
            return answer