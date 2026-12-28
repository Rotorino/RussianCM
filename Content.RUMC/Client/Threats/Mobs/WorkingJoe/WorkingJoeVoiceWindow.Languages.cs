using System.Linq;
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

    private void SetLanguages()
    {
        _russianLines.Clear();
        _englishLines.Clear();
        foreach (var line in _allLines)
        {
            var language = line.English ? _englishLines : _russianLines;
            language.Add(line);
        }

        EnglishRecordings.Visible = _russianLines.Count > 0 && _englishLines.Count > 0;
        UpdateLanguage();
    }

    private string LineText(WorkingJoeVoiceLine line)
    {
        if (!EnglishRecordings.Visible || (!_showFavorites && _selectedCategory != "__recent"))
            return line.DisplayName;

        return Loc.GetString(line.English ? "cmu-joe-voice-line-english" : "cmu-joe-voice-line-russian",
            ("line", line.DisplayName));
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
