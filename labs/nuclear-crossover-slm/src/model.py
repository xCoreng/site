"""A small decision language model, System One style.

Input: a question, the answer options, and the state (one token per sample).
Output: one score per option, read at that option's own position, in a single
forward pass. No text is generated. Softmax within each question gives the
probabilities.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
from features import L, NB

QUESTIONS = {
    "trend": ("lateral", "up", "down"),
    "cross": ("no", "yes"),
    "data": ("clean", "spike", "dropout"),
}
N_OPT = sum(len(v) for v in QUESTIONS.values())
SLICES, _i = {}, 0
for _q, _o in QUESTIONS.items():
    SLICES[_q] = slice(_i, _i + len(_o))
    _i += len(_o)


class Block(nn.Module):
    def __init__(self, d, heads):
        super().__init__()
        self.h = heads
        self.n1, self.n2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.qkv, self.out = nn.Linear(d, 3 * d), nn.Linear(d, d)
        self.ff = nn.Sequential(nn.Linear(d, 3 * d), nn.GELU(), nn.Linear(3 * d, d))

    def forward(self, x):
        B, N, d = x.shape
        q, k, v = self.qkv(self.n1(x)).view(B, N, 3, self.h, d // self.h).permute(2, 0, 3, 1, 4)
        a = F.scaled_dot_product_attention(q, k, v)
        x = x + self.out(a.transpose(1, 2).reshape(B, N, d))
        return x + self.ff(self.n2(x))


class DecisionSLM(nn.Module):
    def __init__(self, d=96, layers=4, heads=4, n_pre=NB):
        super().__init__()
        self.tok = nn.ModuleList(nn.Embedding(NB, d) for _ in range(4))
        self.pos = nn.Parameter(torch.zeros(L, d))
        self.pair, self.kind = nn.Embedding(3, d), nn.Embedding(2, d)
        self.level = nn.Embedding(40, d)
        self.options = nn.Parameter(torch.randn(N_OPT, d) * 0.02)
        self.blocks = nn.ModuleList(Block(d, heads) for _ in range(layers))
        self.norm = nn.LayerNorm(d)
        self.score = nn.Linear(d, 1)
        self.next_token = nn.Linear(d, n_pre)      # used only in pretraining
        nn.init.normal_(self.pos, std=0.02)
        for m in self.modules():
            if isinstance(m, nn.Embedding):
                nn.init.normal_(m.weight, std=0.02)

    def embed_state(self, tokens):
        return sum(e(tokens[..., i]) for i, e in enumerate(self.tok)) + self.pos[:tokens.shape[1]]

    def forward(self, tokens, level, pair, kind):
        B = tokens.shape[0]
        head = torch.stack([self.pair(pair), self.kind(kind), self.level(level)], 1)
        opts = self.options.expand(B, -1, -1)
        x = torch.cat([head, opts, self.embed_state(tokens)], 1)
        for b in self.blocks:
            x = b(x)
        x = self.norm(x[:, 3:3 + N_OPT])
        return self.score(x).squeeze(-1)               # (B, N_OPT) logits

    def pretrain_logits(self, tokens):
        """Causal next-sample prediction, the classic language model task."""
        x = self.embed_state(tokens)
        N = x.shape[1]
        mask = torch.triu(torch.full((N, N), float("-inf"), device=x.device), 1)
        for b in self.blocks:
            B, _, d = x.shape
            q, k, v = b.qkv(b.n1(x)).view(B, N, 3, b.h, d // b.h).permute(2, 0, 3, 1, 4)
            a = F.scaled_dot_product_attention(q, k, v, attn_mask=mask)
            x = x + b.out(a.transpose(1, 2).reshape(B, N, d))
            x = x + b.ff(b.n2(x))
        return self.next_token(self.norm(x))
