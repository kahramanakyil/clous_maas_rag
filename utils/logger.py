import logging
import os
from datetime import datetime

class SafeStreamHandler(logging.StreamHandler):
    """Stream handler that replaces unencodable characters instead of crashing."""
    def emit(self, record):
        try:
            msg = self.format(record)
            stream = self.stream
            # Replace characters that can't be encoded by the stream
            stream.write(msg.encode(stream.encoding, errors='replace').decode(stream.encoding))
            stream.write(self.terminator)
            self.flush()
        except Exception:
            self.handleError(record)

def setup_logger(name="clous_rag", log_dir="logs"):
    os.makedirs(log_dir, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    # File handler (daily)
    date_str = datetime.now().strftime("%Y-%m-%d")
    fh = logging.FileHandler(f"{log_dir}/{date_str}.log", encoding='utf-8')
    fh.setLevel(logging.DEBUG)

    # Console handler with safe encoding
    ch = SafeStreamHandler()
    ch.setLevel(logging.INFO)

    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    fh.setFormatter(formatter)
    ch.setFormatter(formatter)

    if not logger.handlers:
        logger.addHandler(fh)
        logger.addHandler(ch)

    return logger