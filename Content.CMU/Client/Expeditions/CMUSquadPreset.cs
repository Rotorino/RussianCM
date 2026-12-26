using System.Linq;
using Robust.Shared.ContentPack;
using Robust.Shared.Utility;

namespace Content.Client.CMU14.Expeditions;

/// <summary>Local deployment template. Positions, targets and live squad IDs are deliberately transient.</summary>
public sealed record CMUSquadPreset(string Name, int Count, string Variant, string Outfit, string Doctrine,
    string SquadKit, List<string> Roles, List<string?> Kits, string NameUnit = "auto")
{
    public const int Capacity = 32;
    private static ResPath File(int index) => new($"/cmu-ai-squad-{index}.txt");

    public static bool ValidName(string name) =>
        name.Length is > 0 and <= 32 && !string.IsNullOrWhiteSpace(name) && !name.Any(char.IsControl);

    public static CMUSquadPreset? Read(IWritableDirProvider data, int index)
    {
        if ((uint) index >= Capacity)
            return null;
        try
        {
            if (!data.TryReadAllText(File(index), out var text) || text.Length > 24000)
                return null;
            var lines = text.Replace("\r\n", "\n").Split('\n');
            if (lines.Length < 6 || !ValidName(lines[0]) || !int.TryParse(lines[1], out var count) ||
                count is < 1 or > 12 || (lines.Length != 6 && lines.Length != 6 + count * 2))
                return null;
            // Old templates only stored the outfit. They follow the kit when no name unit is specified.
            var outfit = lines[3].Split('|', 2);
            var preset = new CMUSquadPreset(lines[0], count, lines[2], outfit[0], lines[4], lines[5], new(), new(),
                outfit.Length == 2 ? outfit[1] : "auto");
            for (var i = 6; i < lines.Length; i += 2)
            {
                preset.Roles.Add(lines[i]);
                preset.Kits.Add(lines[i + 1] == "*" ? null : lines[i + 1]);
            }
            return preset;
        }
        catch (Exception)
        {
            return null;
        }
    }

    public static bool Write(IWritableDirProvider data, int index, CMUSquadPreset? preset)
    {
        if ((uint) index >= Capacity)
            return false;
        try
        {
            if (preset == null)
            {
                data.Delete(File(index));
                return true;
            }
            if (!ValidName(preset.Name) || preset.Count is < 1 or > 12 ||
                preset.Roles.Count != preset.Kits.Count || preset.Roles.Count != 0 && preset.Roles.Count != preset.Count)
                return false;
            var lines = new List<string> { preset.Name, preset.Count.ToString(), preset.Variant,
                preset.NameUnit == "auto" ? preset.Outfit : $"{preset.Outfit}|{preset.NameUnit}",
                preset.Doctrine, preset.SquadKit };
            for (var i = 0; i < preset.Roles.Count; i++)
            {
                lines.Add(preset.Roles[i]);
                lines.Add(preset.Kits[i] ?? "*");
            }
            if (lines.Any(line => line.Any(char.IsControl)))
                return false;
            data.WriteAllText(File(index), string.Join("\n", lines));
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }
}
