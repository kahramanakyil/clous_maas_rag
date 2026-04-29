import os
import time
import json
import uuid
import logging
from flask import Flask, render_template, request, jsonify, Response, redirect, url_for
from werkzeug.utils import secure_filename

from config import Config, DEFAULT_MODEL
import modules.ingestion.file_handler as file_handler
from modules.embeddings.embedder import Embedder
from modules.retrieval.vector_search import VectorSearch
from modules.privacy.profiler import SensitivityProfiler
from modules.privacy.anonymizer import Anonymizer
from modules.llm.maas_client import MaasClient
from modules.graph.kuzu_ops import KnowledgeGraph
from modules.graph.entity_extractor import EntityExtractor
from utils.logger import setup_logger

# Initialize components
logger = setup_logger()
Config.init_app()
app = Flask(__name__)
app.config.from_object(Config)

embedder = Embedder()
vector_search = VectorSearch(embedder=embedder)
profiler = SensitivityProfiler()
anonymizer = Anonymizer()
maas_client = MaasClient()
graph_db = KnowledgeGraph()
entity_extractor = EntityExtractor()

# Temporary in-memory storage for un-indexed uploads (if needed)
TEMP_UPLOADS = {}

def route_model(question, context_len):
    """Simple agentic router: picks model based on complexity and context size."""
    if len(question) > 200 or context_len > 4000:
        return "deepseek-v3.2"  # More capable
    return "deepseek-v4-flash"  # Faster/Cheaper

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/chat')
def chat_page():
    return render_template('chat.html')

@app.route('/privacy')
def privacy_page():
    return render_template('privacy.html')

# ---------- Phase 1: Knowledge Base Management ----------

@app.route('/kb/files', methods=['GET'])
def list_files():
    include_temporary = request.args.get('temporary') == 'true'
    only_temporary = request.args.get('only_temporary') == 'true'
    
    if only_temporary:
        registry = vector_search._load_registry()
        stats = {k: v for k, v in registry.items() if v.get('is_temporary', False)}
    else:
        stats = vector_search.list_files(include_temporary=include_temporary)
    return jsonify(stats)

import threading

# Global task state for progress tracking
TASKS = {}

def update_task(task_id, status, progress, message, is_temporary=None):
    if task_id not in TASKS:
        TASKS[task_id] = {
            "status": status,
            "progress": progress,
            "message": message,
            "updated_at": time.time(),
            "is_temporary": False
        }
    else:
        TASKS[task_id].update({
            "status": status,
            "progress": progress,
            "message": message,
            "updated_at": time.time()
        })
    if is_temporary is not None:
        TASKS[task_id]["is_temporary"] = is_temporary
        
    logger.info(f"Task {task_id} [{progress}%]: {message}")

@app.route('/tasks')
def list_tasks():
    return jsonify(TASKS)

@app.route('/upload/progress/<task_id>')
def upload_progress(task_id):
    def generate():
        while True:
            if task_id in TASKS:
                task = TASKS[task_id]
                yield f"data: {json.dumps(task)}\n\n"
                if task['status'] in ['completed', 'failed']:
                    break
            time.sleep(1)
    return Response(generate(), mimetype='text/event-stream')

@app.route('/tasks/cancel/<task_id>', methods=['POST'])
def cancel_task(task_id):
    if task_id in TASKS:
        TASKS[task_id]['status'] = 'cancelled'
        TASKS[task_id]['message'] = 'Task cancelled by user.'
        return jsonify({'status': 'ok'}), 200
    return jsonify({'error': 'Task not found'}), 404

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    filename = secure_filename(file.filename)
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(save_path)
    
    is_temporary = request.form.get('temporary') == 'true'
    
    # Check for existing active task for the same file
    for existing_id, existing_task in TASKS.items():
        msg = existing_task.get('message', '')
        if filename in msg and existing_task.get('status') == 'processing':
            return jsonify({"status": "error", "message": f"File {filename} is already being processed."}), 400

    task_id = str(uuid.uuid4())
    update_task(task_id, "processing", 10, f"Saved {filename} to disk...", is_temporary)

    def background_process(t_id, path, fname, temp):
        def check_stop():
            return TASKS.get(t_id, {}).get('status') == 'cancelled'

        try:
            # Step 1: Parsing
            update_task(t_id, "processing", 30, f"Parsing {fname} and extracting text...")
            file_result = file_handler.process_file(
                path, 
                original_filename=fname,
                progress_callback=lambda p, m: update_task(t_id, "processing", p, m),
                should_stop=check_stop
            )
            chunks = file_result['chunks']
            
            if check_stop(): raise InterruptedError("Cancelled")

            # Add temporary flag to metadata
            for chunk in chunks:
                chunk['metadata']['is_temporary'] = temp
                chunk['metadata']['source'] = fname
                
            update_task(t_id, "processing", 50, "Extracting entities and building knowledge graph...")
            all_text = "\n".join([c['text'] for c in chunks])
            
            if check_stop(): raise InterruptedError("Cancelled")
            
            entities = entity_extractor.extract(all_text)
            graph_db.upsert_document_entities(fname, entities)

            if check_stop(): raise InterruptedError("Cancelled")

            # Step 3: Privacy (Parallelized)
            update_task(t_id, "processing", 70, "Scanning for PII and applying privacy masks...")
            
            from concurrent.futures import ThreadPoolExecutor
            
            def process_single_chunk(i_chunk):
                idx, chunk = i_chunk
                if check_stop(): return None
                
                score, results = profiler.profile(chunk['text'], chunk.get('metadata'))
                chunk['sensitivity'] = score
                if score >= Config.SENSITIVITY_THRESHOLD:
                    chunk['metadata']['original_text'] = chunk['text']
                    chunk['text'] = anonymizer.anonymize(chunk['text'], results)
                    chunk['metadata']['anonymized'] = True
                else:
                    chunk['metadata']['anonymized'] = False
                return chunk

            with ThreadPoolExecutor(max_workers=4) as pool:
                # Map the work
                results_list = list(pool.map(process_single_chunk, enumerate(chunks)))
                
            processed_chunks = [c for c in results_list if c is not None]
            if len(processed_chunks) < len(chunks) and check_stop():
                 raise InterruptedError("Cancelled")

            # Step 4: Indexing
            update_task(t_id, "processing", 90, f"Indexing {len(chunks)} chunks into vector database...")
            vector_search.add_chunks(processed_chunks, fname, is_temporary=temp)

            if temp:
                update_task(t_id, "completed", 100, f"Success! {fname} is now in your session context.")
            else:
                update_task(t_id, "completed", 100, f"Success! {fname} is now in your knowledge base.")
        except Exception as e:
            logger.error(f"Task {t_id} failed: {e}")
            update_task(t_id, "failed", 0, f"Error: {str(e)}")

    threading.Thread(target=background_process, args=(task_id, save_path, filename, is_temporary)).start()

    return jsonify({
        'task_id': task_id,
        'filename': filename
    }), 200

@app.route('/kb/delete/<filename>', methods=['DELETE'])
def delete_file(filename):
    try:
        vector_search.delete_file(filename)
        graph_db.delete_document(filename)
        return jsonify({'message': f'{filename} deleted'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ---------- Phase 2: Q&A Engine ----------

@app.route('/ask', methods=['POST'])
def ask():
    data = request.get_json()
    question = data.get('question', '')
    use_library = data.get('use_library', True)
    temp_file = data.get('temp_file', None)
    model = data.get('model', DEFAULT_MODEL)
    thinking = data.get('thinking', False)

    if not question:
        return jsonify({'error': 'Question is required'}), 400

    # Anonymize question if it contains PII
    score, results = profiler.profile(question)
    if score >= Config.SENSITIVITY_THRESHOLD:
        safe_question = anonymizer.anonymize(question, results)
        user_role = 'admin' # logic for roles
    else:
        safe_question = question
        user_role = 'admin'

    try:
        # Retrieve context
        if temp_file:
            # If a specific session file is provided, search only it (ignoring the global library toggle)
            retrieved = vector_search.search(
                safe_question, 
                top_k=10, 
                filter_filename=temp_file
            )
        elif use_library:
            # Search BOTH library and temporary files if library mode is ON
            retrieved = vector_search.search(
                safe_question, 
                top_k=10, 
                filter_temporary=None
            )
        else:
            # Library OFF: Search ONLY temporary files
            retrieved = vector_search.search(
                safe_question, 
                top_k=10, 
                filter_temporary=True
            )
            
        context = "\n\n".join([r['text'] for r in retrieved]) if retrieved else ""

        # Model routing
        if not data.get('model'):
            model = "deepseek-v3.2" # Force higher quality model for policy questions

        result = maas_client.generate(
            system="""You are Clous AI, a precise corporate policy assistant. 
1. IMPORTANT: Answer in the SAME LANGUAGE as the user's question.
2. If the user asks for a limit, rate, or rule, PRIORITIZE the 'Rate Card' and 'Limits' sections.
3. IGNORE people and names in the 'Audit Cases' or 'Vaka Örnekleri' sections unless specifically asked about them.
4. Note: placeholders like [PERSON_XXXX] are real entities. Treat them normally.
5. If you cannot find the exact answer, say so based on the provided documents.
6. Provide clear, direct, and data-driven answers.""",
            context=context,
            question=safe_question,
            model=model,
            thinking=thinking
        )

        # De‑anonymize answer
        final_answer = anonymizer.deanonymize(result['answer'], user_role)

        return jsonify({
            'answer': final_answer,
            'thinking': result.get('thinking'),
            'usage': result['usage'],
            'cost_usd': result['cost_usd'],
            'latency_s': result['latency_s'],
            'model': result['model'],
            'sources': retrieved
        }), 200
    except Exception as e:
        logger.error(f"Error in /ask: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/ask/stream', methods=['POST'])
def ask_stream():
    data = request.get_json()
    question = data.get('question', '')
    use_library = data.get('use_library', True)
    model = data.get('model', DEFAULT_MODEL)
    thinking = data.get('thinking', True)

    if not question:
        return jsonify({'error': 'Question is required'}), 400

    # Anonymize question
    score, results = profiler.profile(question)
    if score >= Config.SENSITIVITY_THRESHOLD:
        safe_question = anonymizer.anonymize(question, results)
    else:
        safe_question = question

    temp_file = data.get('temp_file', None)

    # Retrieve context
    if temp_file:
        retrieved = vector_search.search(
            safe_question, 
            top_k=10, 
            filter_filename=temp_file
        )
    elif use_library:
        retrieved = vector_search.search(
            safe_question, 
            top_k=10, 
            filter_temporary=None
        )
    else:
        retrieved = vector_search.search(
            safe_question, 
            top_k=10, 
            filter_temporary=True
        )
        
    context = "\n\n".join([r['text'] for r in retrieved]) if retrieved else ""

    def generate():
        try:
            full_answer = ""
            yielded_length = 0
            
            for chunk in maas_client.generate_stream(
                system="""You are Clous AI, a precise corporate policy assistant. 
1. IMPORTANT: Answer in the SAME LANGUAGE as the user's question.
2. If the user asks for a limit, rate, or rule, PRIORITIZE the 'Rate Card' and 'Limits' sections.
3. IGNORE people and names in the 'Audit Cases' or 'Vaka Örnekleri' sections unless specifically asked about them.
4. Note: placeholders like [PERSON_XXXX] are real entities. Treat them normally.
5. If you cannot find the exact answer, say so based on the provided documents.
6. Provide clear, direct, and data-driven answers.""",
                context=context,
                question=safe_question,
                model=model,
                thinking=thinking
            ):
                if 'error' in chunk:
                    yield f"data: {json.dumps({'error': chunk['error']})}\n\n"
                    continue
                    
                if chunk.get('event') == 'content_delta':
                    full_answer += chunk['text']
                    
                    unyielded = full_answer[yielded_length:]
                    # Buffer if we have an unclosed bracket (potential anonymization tag)
                    if '[' in unyielded and ']' not in unyielded[unyielded.rfind('['):]:
                        continue
                        
                    # Deanonymize the accumulated text
                    deanonymized_full = anonymizer.deanonymize(full_answer, 'admin')
                    
                    if len(deanonymized_full) > yielded_length:
                        delta = deanonymized_full[yielded_length:]
                        yield f"data: {json.dumps({'event': 'content_delta', 'text': delta})}\n\n"
                        yielded_length = len(deanonymized_full)
                        
                elif chunk.get('event') == 'thinking_delta':
                    yield f"data: {json.dumps(chunk)}\n\n"
                elif chunk.get('event') == 'done':
                    # Flush any remaining buffer if needed
                    deanonymized_full = anonymizer.deanonymize(full_answer, 'admin')
                    if len(deanonymized_full) > yielded_length:
                        delta = deanonymized_full[yielded_length:]
                        yield f"data: {json.dumps({'event': 'content_delta', 'text': delta})}\n\n"
                    yield f"data: {json.dumps(chunk)}\n\n"
                    
        except Exception as e:
            logger.error(f"Stream error: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return Response(generate(), mimetype='text/event-stream')

# ---------- Phase 3: Privacy & Security ----------

@app.route('/api/privacy/stats')
def privacy_stats():
    # Real implementation querying the anonymizer and profiler logs
    stats_data = anonymizer.get_stats()
    mappings = anonymizer.get_all_mappings(limit=15)
    
    # We'll return mock/real stats combined
    stats = {
        'documents_processed': 12, # mock
        'sensitive_chunks': 45, # mock
        'entities_anonymized': stats_data['total_entities'],
        'entity_types': stats_data['types_breakdown'],
        'recent_mappings': mappings,
        'sample_original': anonymizer.last_sample['original'],
        'sample_anon': anonymizer.last_sample['anon']
    }
    
    return jsonify(stats)

# ---------- Phase 4: Agentic Workflow ----------
@app.route('/agents')
def agents_page():
    return render_template('agents.html')

@app.route('/api/agent/run/stream', methods=['POST'])
def agent_run_stream():
    data = request.get_json()
    task = data.get('task', '')

    def generate():
        try:
            # Step 1: Security Agent
            yield f"data: {json.dumps({'agent': 'Security', 'status': 'start', 'message': 'Analiz ediliyor: İstek güvenlik ihlali veya PII içeriyor mu?'})}\n\n"
            time.sleep(1) # Visual delay for demo
            
            score, results = profiler.profile(task)
            is_sensitive = score >= Config.SENSITIVITY_THRESHOLD
            
            if is_sensitive:
                safe_task = anonymizer.anonymize(task, results)
                yield f"data: {json.dumps({'agent': 'Security', 'status': 'done', 'message': f'Hassas veri tespit edildi ve maskelendi. Güvenli Sorgu: {safe_task}'})}\n\n"
            else:
                safe_task = task
                yield f"data: {json.dumps({'agent': 'Security', 'status': 'done', 'message': 'Sorun bulunmadı, sorgu güvenli.'})}\n\n"
            
            # Step 2: Researcher Agent
            yield f"data: {json.dumps({'agent': 'Researcher', 'status': 'start', 'message': 'RAG ve Bilgi Grafiği veritabanları taranıyor...'})}\n\n"
            time.sleep(1) # Visual delay for demo
            
            retrieved = vector_search.search(safe_task, top_k=3, filter_temporary=None)
            context = "\n\n".join([r['text'] for r in retrieved]) if retrieved else ""
            
            # For demo: also query Kuzu/Graph if entity extractor finds something
            entities = entity_extractor.extract(safe_task)
            graph_info = []
            for ent in entities:
                ent_name = ent.get('name')
                related = graph_db.query_related(ent_name)
                if related:
                    graph_info.append(f"{ent_name} ile ilişkili: {', '.join(related)}")
            
            if graph_info:
                context += "\n\n--- Graph DB Bilgileri ---\n" + "\n".join(graph_info)
                yield f"data: {json.dumps({'agent': 'Researcher', 'status': 'done', 'message': f'Vektörlerden {len(retrieved)} belge ve Bilgi Grafiğinden {len(graph_info)} ilişki bulundu.'})}\n\n"
            else:
                yield f"data: {json.dumps({'agent': 'Researcher', 'status': 'done', 'message': f'Vektör veritabanından {len(retrieved)} belge bulundu.'})}\n\n"
                
            # Step 3: Analyst Agent
            yield f"data: {json.dumps({'agent': 'Analyst', 'status': 'start', 'message': 'MaaS Reasoning modeli ile sentezleniyor...'})}\n\n"
            
            system_prompt = """Sen Otonom bir Analist Ajansın. Araştırmacı Ajan tarafından sağlanan bağlamı ve Bilgi Grafiği (Graph DB) notlarını kullanarak kullanıcının görevini/sorusunu yerine getir.
Lütfen sadece elde ettiğin verilere dayanarak net, kurumsal ve açıklayıcı bir yanıt ver."""
            
            full_answer = ""
            yielded_length = 0
            
            for chunk in maas_client.generate_stream(
                system=system_prompt,
                context=context,
                question=safe_task,
                model="deepseek-v3.2", # Use reasoning model for Analyst
                thinking=True
            ):
                if 'error' in chunk:
                    yield f"data: {json.dumps({'error': chunk['error']})}\n\n"
                    continue
                    
                if chunk.get('event') == 'content_delta':
                    full_answer += chunk['text']
                    unyielded = full_answer[yielded_length:]
                    if '[' in unyielded and ']' not in unyielded[unyielded.rfind('['):]:
                        continue
                        
                    deanonymized_full = anonymizer.deanonymize(full_answer, 'admin')
                    if len(deanonymized_full) > yielded_length:
                        delta = deanonymized_full[yielded_length:]
                        yield f"data: {json.dumps({'agent': 'Analyst', 'event': 'content_delta', 'text': delta})}\n\n"
                        yielded_length = len(deanonymized_full)
                        
                elif chunk.get('event') == 'thinking_delta':
                    # Optional: We can stream the thinking of the Analyst Agent
                    pass 
                elif chunk.get('event') == 'done':
                    deanonymized_full = anonymizer.deanonymize(full_answer, 'admin')
                    if len(deanonymized_full) > yielded_length:
                        delta = deanonymized_full[yielded_length:]
                        yield f"data: {json.dumps({'agent': 'Analyst', 'event': 'content_delta', 'text': delta})}\n\n"
                    
                    yield f"data: {json.dumps({'agent': 'Analyst', 'status': 'done', 'message': 'Analiz tamamlandı.', 'metrics': chunk})}\n\n"
                    
        except Exception as e:
            logger.error(f"Agent Stream error: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return Response(generate(), mimetype='text/event-stream')

if __name__ == '__main__':
    app.run(debug=True, use_reloader=False, port=5000)