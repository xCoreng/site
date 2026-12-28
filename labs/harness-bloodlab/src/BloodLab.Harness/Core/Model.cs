using Microsoft.Extensions.AI;

namespace BloodLab.Harness;

public static class Model
{
    /// <summary>Same sampling settings for every variant. Keys are the ones the Ollama adapter reads.</summary>
    public static ChatOptions Options(int contextWindow = 8192, long seed = 42) => new()
    {
        Temperature = 0.1f,
        Seed = seed,
        MaxOutputTokens = 900,
        AdditionalProperties = new AdditionalPropertiesDictionary { ["num_ctx"] = contextWindow, ["think"] = false },
    };
}
