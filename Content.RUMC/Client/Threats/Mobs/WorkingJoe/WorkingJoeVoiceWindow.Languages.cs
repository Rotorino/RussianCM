using System.Linq;
using Content.Shared.Chat.Prototypes;
using Content.Shared.CMU14.Threats.Mobs.WorkingJoe;

namespace Content.Client.CMU14.Threats.Mobs.WorkingJoe;

public sealed partial class WorkingJoeVoiceWindow
{
    private readonly List<WorkingJoeVoiceLine> _russianLines = new();
    private readonly List<WorkingJoeVoiceLine> _englishLines = new();

    private List<WorkingJoeVoiceLine> LanguageLines
        => _russianLines.Count == 0 || (_englishLines.Count > 0 && EnglishRecordings.Pressed)
            ? _englishLines
            : _russianLines;

    private void SetLanguages(EmoteSoundsPrototype russian)
    {
        _russianLines.Clear();
        _englishLines.Clear();
        foreach (var line in _allLines)
        {
            var language = russian.Sounds.ContainsKey(line.EmoteId) ? _russianLines : _englishLines;
            language.Add(line);
        }

        EnglishRecordings.Visible = _russianLines.Count > 0 && _englishLines.Count > 0;
        UpdateLanguage();
    }

    private void UpdateLanguage()
    {
        if (_selectedCategory is not (null or "__recent")
            && !LanguageLines.Any(line => line.Category == _selectedCategory))
            _selectedCategory = null;

        RebuildCategories();
        RebuildList();
    }
}
