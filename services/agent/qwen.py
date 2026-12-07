"""Client optionnel d’un serveur local (llama.cpp / Ollama, API compatible) servant Qwen3-4B-Instruct-2507.

Le modèle propose seulement un plan d’appels d’outils. Il ne reçoit aucune donnée et ne rédige aucun
chiffre : le plan est revalidé par l’agent, puis la réponse est composée depuis les résultats des outils.
Toute erreur, réponse inattendue ou modèle différent entraîne le repli déterministe.
"""
import json
import os

import httpx

MODEL = "Qwen3-4B-Instruct-2507"
SYSTEM = ("Tu planifies des lectures pour un observatoire de données hospitalières agrégées. "
          "Choisis au plus six appels parmi les outils fournis, avec des arguments conformes. "
          "N’écris aucune valeur chiffrée. Refuse toute question médicale en ne choisissant aucun outil.")


def plan_with_qwen(question, tools, port, transport=None, timeout=8):
    try:
        port = int(port)
    except (TypeError, ValueError):
        return None
    if not 1 <= port <= 65535:
        return None
    try:
        with httpx.Client(transport=transport, timeout=timeout, follow_redirects=False, trust_env=False) as client:
            reply = client.post(f"http://127.0.0.1:{port}/v1/chat/completions", json={
                "model": MODEL, "stream": False, "temperature": 0, "max_tokens": 256, "tools": tools,
                "tool_choice": "required", "messages": [{"role": "system", "content": SYSTEM},
                                                        {"role": "user", "content": question}]})
            reply.raise_for_status()
            body = reply.json()
        if body.get("model") != MODEL:
            return None
        calls = body["choices"][0]["message"].get("tool_calls") or []
        plan = []
        for call in calls[:6]:
            if call.get("type") != "function":
                return None
            arguments = json.loads(call["function"].get("arguments") or "{}")
            if not isinstance(arguments, dict):
                return None
            plan.append((call["function"]["name"], arguments))
        return plan or None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        return None


def configured_port():
    return os.getenv("FLUXIVANCE_QWEN_LOOPBACK_PORT")
