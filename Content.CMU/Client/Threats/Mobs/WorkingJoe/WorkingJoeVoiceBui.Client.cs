using Content.Shared.CMU14.Threats.Mobs.WorkingJoe;
using Content.Shared.Chat.Prototypes;
using Robust.Shared.Audio; // RuMC edit
using Robust.Shared.ContentPack;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Threats.Mobs.WorkingJoe;

public sealed partial class WorkingJoeVoiceBui : BoundUserInterface
{
    [Dependency] private ILocalizationManager _loc = default!;
    [Dependency] private IPrototypeManager _proto = default!;
    [Dependency] private IResourceManager _resource = default!;
    private WorkingJoeVoiceFavorites? _favorites;

    private WorkingJoeVoiceWindow? _window;

    public WorkingJoeVoiceBui(EntityUid owner, Enum uiKey) : base(owner, uiKey) { IoCManager.InjectDependencies(this); }

    protected override void Open()
    {
        base.Open();

        _favorites ??= new(_resource);

        _window = new(_favorites);
        _window.OnClose += Close;
        _window.OnLineSelected += OnLineSelected;

        var voice = EntMan.GetComponent<WorkingJoeVoiceComponent>(Owner);
        var russian = _proto.Index(WorkingJoeVoiceComponent.RussianSounds).Sounds; // RuMC edit
        var lines = new List<WorkingJoeVoiceLine>();
        foreach (EmotePrototype emote in _proto.EnumeratePrototypes<EmotePrototype>())
        {
            if (emote.Whitelist?.Tags == null)
                continue;
            if (!emote.Whitelist.Tags.Contains(voice.VoiceTag))
                continue;

            // RuMC edit start: Russian and original recordings can coexist.
            var hasRussian = russian.ContainsKey(emote.ID);
            var name = _loc.GetString(emote.Name);
            var category = emote.Category.ToString();
            if (hasRussian)
                AddRecording(english: false);
            if (_proto.HasIndex<SoundCollectionPrototype>(voice.SoundPrefix + emote.ID))
                AddRecording(english: true);

            void AddRecording(bool english)
            {
                lines.Add(new()
                {
                    EmoteId = emote.ID,
                    DisplayName = name,
                    Category = category,
                    English = english,
                    // Keep existing favorites on their current recording.
                    RecordingId = english && hasRussian ? $"{emote.ID}:en" : emote.ID,
                });
            }
            // RuMC edit end
        }

        _window.SetLines(lines); // RuMC edit
        _window.OpenCentered();
    }

    // RuMC edit start
    private void OnLineSelected(WorkingJoeVoiceLine line)
        => SendMessage(new WorkingJoePlayLineMessage(line.EmoteId, line.English));
    // RuMC edit end

    protected override void Dispose(bool disposing)
    {
        base.Dispose(disposing);
        if (disposing)
            _window?.Close();
    }
}
