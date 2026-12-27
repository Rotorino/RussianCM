using System.Text.RegularExpressions;
using Content.Server.CMU14.Round;

namespace Content.Server._RMC14.Chat.Chat;

public sealed partial class CMChatSystem
{
    [Dependency] private PlatoonSpawnRuleSystem _cmuPlatoons = default!;

    [GeneratedRegex(@"\bgovfor\b", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex GovforWord();

    private string ReplaceCMUGovfor(string message)
    {
        if (!message.Contains("govfor", StringComparison.OrdinalIgnoreCase))
            return message;

        var name = _cmuPlatoons.SelectedGovforPlatoon?.ID switch
        {
            "CMBCIU" => "CMB CIU",
            "RMC" => Loc.GetString("cmu-chat-royal-marines"),
            "WEYU" => "WY PMC",
            "ProdigySF" => "Prodigy",
            "USCM" or "UPP" or "LACN" or "BEAR" or "VAIPO" or "HAZOPS" => _cmuPlatoons.SelectedGovforPlatoon.ID,
            _ => Loc.GetString("cmu-chat-government"),
        };
        return GovforWord().Replace(message, _ => name);
    }
}
