using A2A;
using A2A.AspNetCore;
using BloodLab.Harness;
using Microsoft.Extensions.AI;
using Microsoft.Extensions.Logging.Abstractions;
using OllamaSharp;

// Prompts and parsers use a dot as the decimal separator on every machine.
System.Globalization.CultureInfo.DefaultThreadCurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;

var builder = WebApplication.CreateBuilder(args);
var url = builder.Configuration["Urls"] ?? "http://127.0.0.1:5102";
var model = builder.Configuration["Ollama:Model"] ?? "qwen3:8b";
var endpoint = new Uri(builder.Configuration["Ollama:Url"] ?? "http://127.0.0.1:11434");
var app = builder.Build();

IChatClient chat = new OllamaApiClient(endpoint, model);
var handler = new ReviewerHandler(chat);
var server = new A2AServer(handler, new InMemoryTaskStore(), new ChannelEventNotifier(), NullLogger<A2AServer>.Instance, new A2AServerOptions());

var card = new AgentCard
{
    Name = "blood-report-reviewer",
    Description = "Reviews a preliminary laboratory summary against its findings.",
    Version = "1.0.0",
    SupportedInterfaces = [new AgentInterface { Url = $"{url}/a2a", ProtocolBinding = "JSONRPC", ProtocolVersion = "1.0" }],
    Capabilities = new AgentCapabilities(),
    DefaultInputModes = ["text/plain"],
    DefaultOutputModes = ["text/plain"],
    Skills = [new AgentSkill { Id = "review", Name = "Review a summary", Description = "Replies APPROVE or REVISE with a reason.", Tags = ["review"] }],
};
app.MapWellKnownAgentCard(card);
app.MapA2A(server, "/a2a");
app.Run(url);

/// <summary>Agent-to-agent protocol: the reviewer is a separate process with its own instructions.</summary>
internal sealed class ReviewerHandler(IChatClient chat) : IAgentHandler
{
    public async Task ExecuteAsync(RequestContext context, AgentEventQueue eventQueue, CancellationToken cancellationToken)
    {
        var input = string.Join('\n', context.Message.Parts.Select(p => p.Text));
        var options = Model.Options();
        options.Instructions = "You review a laboratory summary against its findings. Reply with APPROVE, or with REVISE: <one sentence> "
                               + "if a flagged result is missing or wrong, a condition is attached to a result that is not flagged, "
                               + "a diagnosis is asserted or treatment is suggested.";
        var response = await chat.GetResponseAsync(input, options, cancellationToken);
        var responder = new MessageResponder(eventQueue, context.ContextId);
        await responder.ReplyAsync(Extraction.StripThinking(response.Text), cancellationToken: cancellationToken);
        eventQueue.Complete(null);
    }
}
