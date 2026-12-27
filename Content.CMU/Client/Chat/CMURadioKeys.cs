using System.Linq;

namespace Content.Client.UserInterface.Systems.Chat;

public static class CMURadioKeys
{
    // Store the key as a numeric character code so punctuation can also be bound.
    public static Dictionary<char, string> Read(string value)
    {
        var keys = new Dictionary<char, string>();
        var entries = value.Split(',');
        for (var i = 0; i < entries.Length; i++)
        {
            var entry = entries[i];
            var split = entry.IndexOf('=');
            if (split < 0)
            {
                // Original saves are a positional list for :1 through :9.
                if (i < 9 && entry.Length > 0)
                    keys[(char) ('1' + i)] = entry;
                continue;
            }

            if (ushort.TryParse(entry.AsSpan(0, split), out var code) && split + 1 < entry.Length)
                keys[char.ToLowerInvariant((char) code)] = entry[(split + 1)..];
        }
        return keys;
    }

    public static string Write(Dictionary<char, string> keys) =>
        string.Join(",", keys.Select(pair => $"{(int) pair.Key}={pair.Value}"));
}
