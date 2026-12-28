# Jev in an agentic workflow: dairy plant lab

Companion code for the xCoreng article. All events are synthetic.

```bash
pip install -r requirements.txt
python -m unittest test_flow            # no model needed
python decision_server.py &             # local stand-in (Qwen3-4B on CPU); NOT Jev
export TYPESAFE_BASE_URL=http://127.0.0.1:8009 TYPESAFE_API_KEY=local-dummy
python demo.py
python evaluate.py keywords && python evaluate.py qwen3-4b && python ablation.py qwen3-4b
```

To call Jev instead, unset `TYPESAFE_BASE_URL`, set a real `TYPESAFE_API_KEY` and
`TYPESAFE_DEFAULT_MODEL=jev-1.16.0`.
