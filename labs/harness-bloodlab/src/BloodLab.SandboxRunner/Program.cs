using System.Globalization;
using System.Text.Json;
using BloodLab.SandboxRunner;

try
{
    using var request = JsonDocument.Parse(Console.In.ReadToEnd());
    var expression = request.RootElement.GetProperty("expression").GetString() ?? "";
    Console.WriteLine(Calculator.Evaluate(expression).ToString("G10", CultureInfo.InvariantCulture));
    return 0;
}
catch (Exception e) when (e is JsonException or FormatException or ArithmeticException or KeyNotFoundException or InvalidOperationException)
{
    Console.Error.WriteLine(e.Message);
    return 1;
}
