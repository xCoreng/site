"""Synthetic internal policies of a fictitious bank, with one checkable fact each. Deterministic."""
import random

# (file stem, area, title, fact sentence, question EN, question PT, answer string)
FACTS = [
 ("credit-cards", "Cards", "Corporate card limits", "The monthly limit of a corporate card for a trading desk analyst is 7,300 reais.", "What is the monthly corporate card limit for a trading desk analyst?", "Qual e o limite mensal do cartao corporativo de um analista da mesa de operacoes?", "7,300"),
 ("travel", "Finance", "Travel expenses", "Meals during domestic travel are reimbursed up to 185 reais per day.", "What is the daily meal reimbursement cap for domestic travel?", "Qual e o teto diario de reembolso de refeicoes em viagem nacional?", "185"),
 ("remote-work", "People", "Remote work", "Employees of the risk department must be in the office at least 3 days per week.", "How many days per week must risk department staff be in the office?", "Quantos dias por semana a area de risco precisa estar no escritorio?", "3 days"),
 ("password", "Security", "Password rules", "Passwords of privileged accounts must be rotated every 45 days.", "How often must privileged account passwords be rotated?", "De quanto em quanto tempo as senhas de contas privilegiadas devem ser trocadas?", "45"),
 ("incident", "Security", "Incident reporting", "A suspected data leak must be reported to the security office within 2 hours.", "How quickly must a suspected data leak be reported to the security office?", "Em quanto tempo uma suspeita de vazamento de dados deve ser comunicada a seguranca?", "2 hours"),
 ("retention", "Legal", "Record retention", "Recordings of trading desk telephone lines are retained for 5 years.", "For how long are trading desk telephone recordings retained?", "Por quanto tempo as gravacoes telefonicas da mesa sao guardadas?", "5 years"),
 ("gifts", "Compliance", "Gifts and entertainment", "Gifts from counterparties above 250 reais must be declined and registered.", "Above what value must a gift from a counterparty be declined?", "Acima de que valor um presente de contraparte deve ser recusado?", "250"),
 ("personal-trading", "Compliance", "Personal account dealing", "Staff must hold a personally traded security for at least 30 calendar days.", "What is the minimum holding period for personal trades?", "Qual e o prazo minimo de permanencia em operacoes pessoais?", "30"),
 ("wire", "Operations", "Outgoing transfers", "Outgoing wire transfers above 2 million reais need a second approval by the treasury head.", "From what amount does an outgoing wire need a second approval?", "A partir de que valor uma transferencia enviada exige segunda aprovacao?", "2 million"),
 ("model-risk", "Risk", "Model validation", "Every pricing model is revalidated every 18 months by the model risk team.", "How often is a pricing model revalidated?", "De quanto em quanto tempo um modelo de precificacao e revalidado?", "18 months"),
 ("backup", "Technology", "Backup and recovery", "The recovery time objective of the order management system is 20 minutes.", "What is the recovery time objective of the order management system?", "Qual e o objetivo de tempo de recuperacao do sistema de gestao de ordens?", "20 minutes"),
 ("vendor", "Procurement", "Vendor onboarding", "A new technology vendor requires due diligence when the annual contract exceeds 120,000 reais.", "At what annual contract value does a technology vendor require due diligence?", "A partir de que valor anual de contrato um fornecedor de tecnologia exige due diligence?", "120,000"),
]

FILLER = [
 "This section applies to all employees, contractors and interns of the institution.",
 "Exceptions require written approval from the area manager and are reviewed every quarter.",
 "The owner of this policy is responsible for keeping the text aligned with internal controls.",
 "Breaches are handled under the code of conduct and may lead to disciplinary measures.",
 "Questions about interpretation should be sent to the policy desk before any action is taken.",
 "Evidence of compliance must be kept in the official repository and shown to auditors on request.",
 "Managers confirm in the annual attestation that their teams know and follow these rules.",
 "Systems that automate a control described here are subject to change management.",
 "Where local law is stricter than this document, local law prevails.",
 "The glossary at the end of the manual defines the terms used in this policy.",
]
HEADINGS = ["Purpose", "Scope", "Roles and responsibilities", "Rules", "Exceptions", "Records", "Review"]


def documents(seed=7, sentences=9):
    """Return {filename: markdown}. The fact sits in one paragraph of the 'Rules' section."""
    rng = random.Random(seed)
    docs = {}
    for stem, area, title, fact, *_ in FACTS:
        parts = [f"# {title} ({area})"]
        for h in HEADINGS:
            body = [rng.choice(FILLER) for _ in range(sentences)]
            if h == "Rules":
                body.insert(rng.randrange(len(body)), fact)
            parts.append(f"## {h}\n\n" + " ".join(body))
        docs[f"{stem}.md"] = "\n\n".join(parts) + "\n"
    return docs
