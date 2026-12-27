using Content.Shared.CCVar;
using Content.Shared.Radio;

namespace Content.Client.UserInterface.Systems.Chat;

public sealed partial class ChatUIController
{
    private string? _savedKeys;
    private Dictionary<char, string> _radioKeys = new();

    private string? ShortcutId(string text)
    {
        if (text.Length < 2 || text[0] != ':')
            return null;
        var saved = _config.GetCVar(CCVars.CMURadioShortcuts);
        if (_savedKeys != saved)
        {
            _radioKeys = CMURadioKeys.Read(saved);
            _savedKeys = saved;
        }
        return _radioKeys.GetValueOrDefault(char.ToLowerInvariant(text[1]));
    }

    private string ResolveRadioShortcut(string text)
    {
        if (ShortcutId(text) is not { } id || !_prototypeManager.TryIndex<RadioChannelPrototype>(id, out var channel))
            return text;
        return $"{channel.RadioPrefix}{channel.KeyCode}{text[2..]}";
    }

    private bool IsUnavailableShortcut(string text) =>
        ShortcutId(text) is { } id &&
        (!TryGetRadioChannel(ResolveRadioShortcut(text), out var channel) || channel?.ID != id);
}
