import os, json, boto3
from botocore.config import Config

_lambda_clients = {}

MAX_TEXT_CHARS = 30000
MAX_BATCH_SIZE = 8

def embed_texts(texts, client):
    if len(texts) > MAX_BATCH_SIZE:
        raise ValueError(f"Cannot embed more than {MAX_BATCH_SIZE} texts in one call")
    texts = [text[:MAX_TEXT_CHARS] for text in texts]
    function_name = os.environ["EmbeddingLambdaFunctionName"]
    payload = json.dumps({"texts": texts})
    response = client.invoke(
        FunctionName=function_name,
        InvocationType="RequestResponse",
        Payload=payload,
    )
    if "FunctionError" in response:
        raise RuntimeError("Embedding Lambda failed")
    
    response_data = json.loads(response["Payload"].read())
    embeddings = response_data["embeddings"]

    if len(embeddings) != len(texts):
        raise RuntimeError("Invalid embedding response")
    
    return embeddings

def get_lambda_client(read_timeout=40):
    if read_timeout not in _lambda_clients:
        _lambda_clients[read_timeout] = boto3.client("lambda", config=Config(
            use_dualstack_endpoint=True,
            connect_timeout=5,
            read_timeout=read_timeout,
            retries={"mode": "standard", "total_max_attempts": 1},
        ))
    return _lambda_clients[read_timeout]
