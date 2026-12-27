using System.Linq;
using Content.Shared.CMU14.Round.GunGame;
using Robust.Shared.ContentPack;
using Robust.Shared.Utility;

namespace Content.Client.CMU14.Round.GunGame;

/// <summary>One local file per slot. Only the equipped look ever leaves the computer.</summary>
internal sealed class CMUGunGameWardrobe(IWritableDirProvider data)
{
    public const int Capacity = 6;
    public const int MaxNameLength = 18;
    internal sealed record Outfit(string Name, CMUGunGameLook Look);

    private static ResPath File(int slot) => new($"/cmu-gun-game-outfit-{slot}.txt");

    // Save stable item keys so catalog reordering can't silently change a saved outfit.
    private static readonly (string Name, string? Sprite)[][] Catalogs =
    [
        CMUGunGameStyles.Uniform, CMUGunGameStyles.Jacket, CMUGunGameStyles.Head,
        CMUGunGameStyles.Mask, CMUGunGameStyles.Eyes, CMUGunGameStyles.Shoes, CMUGunGameStyles.Gloves,
        CMUGunGameStyles.Hair,
    ];

    public static bool ValidName(string name) =>
        name.Length is > 0 and <= MaxNameLength && !string.IsNullOrWhiteSpace(name) &&
        !name.Any(char.IsControl);

    public Outfit? Read(int slot)
    {
        if ((uint) slot >= Capacity)
            return null;

        string? text;
        try
        {
            if (!data.TryReadAllText(File(slot), out text))
                return null;
        }
        catch (Exception)
        {
            // An inaccessible local file must not prevent opening the lobby.
            return null;
        }

        var lines = text.Replace("\r\n", "\n").Split('\n');
        // Older outfits have seven items and no hair entry before the final xeno tint.
        if (lines.Length is not (9 or 10) || !ValidName(lines[0]) || !ParseTint(lines[^1], out var xeno))
            return null;

        var items = new CMUGunGameGarment[Catalogs.Length];
        for (var i = 0; i < lines.Length - 2; i++)
        {
            var fields = lines[i + 1].Split(' ');
            if (fields.Length != 2 || !ParseTint(fields[1], out var tint))
                return null;

            var style = Array.FindIndex(Catalogs[i], option => option.Name == fields[0]);
            if (style is < 0 or > byte.MaxValue)
                return null;
            items[i] = new CMUGunGameGarment((byte) style, tint);
        }

        return new Outfit(lines[0], new CMUGunGameLook(items[0], items[1], items[2], items[3],
            items[4], items[5], items[6], xeno, items[7]));
    }

    private static bool ParseTint(string text, out CMUGunGameTint? tint)
    {
        tint = null;
        if (text == "-")
            return true;
        if (text.Length != 7 || text[0] != '#' || !Color.TryFromHex(text, out var color))
            return false;
        tint = CMUGunGameTint.From(color);
        return true;
    }

    public bool Write(int slot, Outfit? outfit)
    {
        if ((uint) slot >= Capacity)
            return false;

        string? contents = null;
        if (outfit != null)
        {
            var (name, look) = outfit;
            if (!ValidName(name) || !look.IsValid)
                return false;

            static string Hex(CMUGunGameTint? tint) => tint?.Color.ToHexNoAlpha() ?? "-";
            var items = new[] { look.Uniform, look.Jacket, look.Head, look.Mask, look.Eyes, look.Shoes, look.Gloves, look.Hair };
            var lines = new List<string> { name };
            for (var i = 0; i < items.Length; i++)
                lines.Add($"{Catalogs[i][items[i].Style].Name} {Hex(items[i].Tint)}");
            lines.Add(Hex(look.Xeno));
            contents = string.Join("\n", lines);
        }

        try
        {
            if (contents == null)
                data.Delete(File(slot));
            else
                data.WriteAllText(File(slot), contents);
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }
}
