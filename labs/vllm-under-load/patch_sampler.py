"""Laboratory-only patch for vLLM 0.36.0 on CPU.

The token sampler is a Triton kernel. On the laboratory machine its CPU compilation did not finish after
several minutes. Every request in the laboratory is greedy (temperature 0), where the kernel reduces to the
index of the largest value, so the patch returns that index with PyTorch and refuses anything else.
No scheduler, cache, admission or HTTP code is changed.
"""
import pathlib, sys

f = pathlib.Path(sys.argv[1]) / "vllm/v1/worker/gpu/sample/gumbel.py"
t = f.read_text()
mark = "    # Enforce contiguity on non-strided input tensors\n    expanded_idx_mapping = expanded_idx_mapping.contiguous()\n    pos = pos.contiguous()\n    if logits_cache_col"
new = ("    if logits_cache is None and bias is None:  # LAB PATCH\n"
       "        assert bool((temperature[expanded_idx_mapping.long()] == 0).all()), 'laboratory patch: greedy only'\n"
       "        return logits.argmax(dim=-1).to(torch.int64)\n")
assert t.count(mark) == 1 and "LAB PATCH" not in t
f.write_text(t.replace(mark, new + mark))
print("patched", f)
