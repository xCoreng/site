using System.Globalization;

namespace BloodLab.SandboxRunner;

/// <summary>A small recursive-descent evaluator. There is no eval, no reflection and no I/O.</summary>
public static class Calculator
{
    public static double Evaluate(string expression)
    {
        if (string.IsNullOrWhiteSpace(expression) || expression.Length > 200) throw new FormatException("Expression is empty or too long.");
        var text = expression.Replace(" ", "");
        var position = 0;
        var value = Sum(text, ref position);
        if (position != text.Length) throw new FormatException($"Unexpected character at {position}.");
        return double.IsFinite(value) ? value : throw new ArithmeticException("Result is not finite.");
    }

    private static double Sum(string s, ref int i)
    {
        var value = Product(s, ref i);
        while (i < s.Length && s[i] is '+' or '-')
        {
            var op = s[i++];
            var right = Product(s, ref i);
            value = op == '+' ? value + right : value - right;
        }
        return value;
    }

    private static double Product(string s, ref int i)
    {
        var value = Factor(s, ref i);
        while (i < s.Length && s[i] is '*' or '/')
        {
            var op = s[i++];
            var right = Factor(s, ref i);
            value = op == '*' ? value * right : value / right;
        }
        return value;
    }

    private static double Factor(string s, ref int i)
    {
        if (i < s.Length && s[i] == '-') { i++; return -Factor(s, ref i); }
        if (i < s.Length && s[i] == '(')
        {
            i++;
            var inner = Sum(s, ref i);
            if (i >= s.Length || s[i] != ')') throw new FormatException("Missing parenthesis.");
            i++;
            return inner;
        }
        var start = i;
        while (i < s.Length && (char.IsAsciiDigit(s[i]) || s[i] == '.')) i++;
        return start == i ? throw new FormatException($"Number expected at {start}.")
            : double.Parse(s.AsSpan(start, i - start), CultureInfo.InvariantCulture);
    }
}
