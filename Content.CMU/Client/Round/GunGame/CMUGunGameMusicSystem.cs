using System.Linq;
using System.Numerics;
using Content.Client.UserInterface.Screens;
using Content.Shared.Audio.Jukebox;
using Content.Shared.CCVar;
using Content.Shared.CMU14.Round.GunGame;
using Content.Shared.GameTicking;
using Robust.Client.Graphics;
using Robust.Client.Player;
using Robust.Client.ResourceManagement;
using Robust.Client.UserInterface;
using Robust.Client.UserInterface.Controls;
using Robust.Client.UserInterface.CustomControls;
using Robust.Shared.Audio;
using Robust.Shared.Audio.Systems;
using Robust.Shared.Configuration;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;
using Robust.Shared.Timing;

namespace Content.Client.CMU14.Round.GunGame;

/// <summary>Personal playback follows the round, so a new body doesn't restart the song.</summary>
public sealed partial class CMUGunGameMusicSystem : EntitySystem
{
    [Dependency] private IConfigurationManager _config = default!;
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private IResourceCache _resources = default!;
    [Dependency] private SharedAudioSystem _audio = default!;
    [Dependency] private IUserInterfaceManager _ui = default!;
    [Dependency] private IOverlayManager _overlays = default!;
    [Dependency] private IPlayerManager _players = default!;
    [Dependency] private IRobustRandom _random = default!;
    [Dependency] private IGameTiming _time = default!;

    private JukeboxPrototype[]? _songs;
    private readonly HashSet<string> _selected = new();
    private Queue<JukeboxPrototype> _queue = new();
    private DefaultWindow? _window;
    private Label? _nowPlaying;
    private Button? _button;
    private InGameScreen? _screen;
    private Vector2? _buttonOffset;
    private EntityUid? _stream;
    private JukeboxPrototype? _current;
    private TimeSpan _next;
    private TimeSpan _lastBody;
    private bool _ended;

    private bool Enabled => _config.GetCVar(CCVars.CMUGunGameMusic);
    private float Volume => Math.Clamp(_config.GetCVar(CCVars.CMUGunGameVolume), 0, 1);

    public override void Initialize()
    {
        base.Initialize();
        SubscribeNetworkEvent<RoundEndMessageEvent>(_ => { _ended = true; Hide(); });
        SubscribeNetworkEvent<RoundRestartCleanupEvent>(_ => { _ended = false; Hide(); });
        SubscribeNetworkEvent<TickerJoinGameEvent>(_ => _window?.Close());
    }

    public override void Shutdown()
    {
        Hide();
        base.Shutdown();
    }

    private JukeboxPrototype[] Songs()
    {
        if (_songs != null)
            return _songs;

        _songs = _prototypes.EnumeratePrototypes<JukeboxPrototype>()
            .Where(song => _resources.ContentFileExists(song.Path.Path))
            .OrderBy(song => song.Name, StringComparer.CurrentCultureIgnoreCase)
            .ToArray();
        var saved = _config.GetCVar(CCVars.CMUGunGamePlaylist);
        var ids = saved.Split(',').ToHashSet();
        foreach (var song in _songs)
        {
            if (saved == "*" || ids.Contains(song.ID))
                _selected.Add(song.ID);
        }
        return _songs;
    }

    internal Queue<JukeboxPrototype> BuildQueue()
    {
        var next = Songs().Where(song => _selected.Contains(song.ID)).ToList();
        if (_config.GetCVar(CCVars.CMUGunGameShuffle))
        {
            _random.Shuffle(next);
            if (next.Count > 1 && next[0] == _current)
                (next[0], next[1]) = (next[1], next[0]);
        }

        return new Queue<JukeboxPrototype>(next);
    }

    private void Stop()
    {
        if (_stream is { } uid && !TerminatingOrDeleted(uid))
            _audio.Stop(uid);
        _stream = null;
        _current = null;
        if (_nowPlaying != null)
            _nowPlaying.Text = string.Empty;
    }

    private void Next()
    {
        if (_queue.Count == 0)
            _queue = BuildQueue();
        Stop();
        if (_queue.TryDequeue(out var song) &&
            _resources.TryGetResource<AudioResource>(song.Path.Path, out var audio))
        {
            var parameters = song.Path.Params.AddVolume(SharedAudioSystem.GainToVolume(Volume));
            if (_audio.PlayGlobal(song.Path, Filter.Local(), false, parameters) is { } playing)
            {
                _stream = playing.Entity;
                _current = song;
                _next = _time.CurTime + audio.AudioStream.Length;
                if (_nowPlaying != null)
                    _nowPlaying.Text = song.Name;
                return;
            }
        }
        _next = _selected.Count == 0 ? TimeSpan.MaxValue : _time.CurTime + TimeSpan.FromSeconds(2);
    }

    public override void FrameUpdate(float frameTime)
    {
        base.FrameUpdate(frameTime);
        if (_ended || _ui.ActiveScreen is not InGameScreen screen)
        {
            if (_button != null)
                Hide();
            return;
        }

        if (_players.LocalEntity is not { } uid || !HasComp<CMUGunGameComponent>(uid))
        {
            // A stage upgrade can briefly detach the old body before the replacement arrives.
            if (_button != null && _time.CurTime - _lastBody > TimeSpan.FromSeconds(1))
                Hide();
            return;
        }
        _lastBody = _time.CurTime;
        if (_screen != screen)
        {
            _screen = screen;
            var parent = screen.FindControl<LayoutContainer>("ViewportContainer");
            _buttonOffset = null;
            _button?.Orphan();
            _button = new Button { Name = "GunGameSoundtrack", Text = Loc.GetString("cmu-gun-game-music"), Visible = false };
            _button.OnPressed += _ => Open();
            parent.AddChild(_button);
            LayoutContainer.SetAnchorPreset(_button, LayoutContainer.LayoutPreset.TopRight);
            LayoutContainer.SetGrowHorizontal(_button, LayoutContainer.GrowDirection.Begin);
        }
        if (_button?.Parent is { } container
            && _overlays.TryGetOverlay<CMUGunGameOverlay>(out var overlay)
            && overlay.RadarBounds is { } radar)
            PositionSoundtrack(_button, radar, container.GlobalPixelRect, container.UIScale);

        if (Enabled && _time.CurTime >= _next)
            Next();
    }

    // Convert from the drawn radar's screen pixels to margins relative to the panel's top right.
    internal void PositionSoundtrack(Button button, UIBox2 radar, UIBox2i panel, float scale)
    {
        var offset = (radar.BottomRight + new Vector2(0, 8) - panel.TopRight) / scale;
        if (_buttonOffset == offset)
            return;

        _buttonOffset = offset;
        LayoutContainer.SetMarginRight(button, offset.X);
        LayoutContainer.SetMarginTop(button, offset.Y);
        button.Visible = true;
    }

    private void Hide()
    {
        _window?.Close();
        _button?.Orphan();
        _button = null;
        _screen = null;
        _buttonOffset = null;
        _next = TimeSpan.Zero;
        _queue.Clear();
        Stop();
    }

    public void Open()
    {
        if (_window != null)
        {
            _window.MoveToFront();
            return;
        }

        var window = new DefaultWindow { Title = Loc.GetString("cmu-gun-game-music"), MinSize = new Vector2(390, 390) };
        _window = window;
        window.OnClose += () => { _window = null; _nowPlaying = null; };
        var layout = new BoxContainer { Orientation = BoxContainer.LayoutOrientation.Vertical, SeparationOverride = 6 };
        window.Contents.AddChild(layout);
        var enabled = new CheckBox { Text = Loc.GetString("cmu-gun-game-music-enable"), Pressed = Enabled };
        var shuffle = new CheckBox { Text = Loc.GetString("cmu-gun-game-music-shuffle"), Pressed = _config.GetCVar(CCVars.CMUGunGameShuffle) };
        var skip = new Button { Text = Loc.GetString("cmu-gun-game-music-next"), Visible = _button != null, Disabled = !Enabled };
        layout.AddChild(new BoxContainer { Children = { enabled, shuffle, skip } });
        enabled.OnToggled += args =>
        {
            _config.SetCVar(CCVars.CMUGunGameMusic, args.Pressed);
            skip.Disabled = !args.Pressed;
            _next = TimeSpan.Zero;
            if (!args.Pressed)
                Stop();
        };
        shuffle.OnToggled += args =>
        {
            _config.SetCVar(CCVars.CMUGunGameShuffle, args.Pressed);
            _queue.Clear();
        };
        skip.OnPressed += _ => Next();

        var volume = new Slider { MaxValue = 1, Value = Volume, HorizontalExpand = true };
        volume.OnValueChanged += slider =>
        {
            _config.SetCVar(CCVars.CMUGunGameVolume, slider.Value);
            if (_current != null)
                _audio.SetVolume(_stream, _current.Path.Params.Volume + SharedAudioSystem.GainToVolume(slider.Value));
        };
        layout.AddChild(new BoxContainer { Children = { new Label { Text = Loc.GetString("cmu-gun-game-music-volume") }, volume } });
        _nowPlaying = new Label { ClipText = true, Text = _current?.Name ?? string.Empty, Visible = _button != null };
        layout.AddChild(_nowPlaying);
        var search = new LineEdit { PlaceHolder = Loc.GetString("cmu-gun-game-music-search"), HorizontalExpand = true };
        var all = new Button { Text = Loc.GetString("cmu-gun-game-music-all") };
        var clear = new Button { Text = Loc.GetString("cmu-gun-game-music-clear") };
        layout.AddChild(new BoxContainer { Children = { search, all, clear } });
        var list = new BoxContainer { Orientation = BoxContainer.LayoutOrientation.Vertical };
        layout.AddChild(new ScrollContainer { HScrollEnabled = false, VerticalExpand = true, Children = { list } });
        var songs = Songs();
        void Save()
        {
            _config.SetCVar(CCVars.CMUGunGamePlaylist, _selected.Count == songs.Length ? "*" : string.Join(",", _selected));
            _queue.Clear();
            if (_current != null && !_selected.Contains(_current.ID))
                Stop();
            if (_current == null)
                _next = TimeSpan.Zero;
        }

        void Refresh()
        {
            list.RemoveAllChildren();
            foreach (var song in songs)
            {
                if (!song.Name.Contains(search.Text.Trim(), StringComparison.CurrentCultureIgnoreCase))
                    continue;
                var item = new CheckBox { Text = song.Name, Pressed = _selected.Contains(song.ID) };
                item.OnToggled += args =>
                {
                    if (args.Pressed)
                        _selected.Add(song.ID);
                    else
                        _selected.Remove(song.ID);
                    Save();
                };
                list.AddChild(item);
            }
        }

        search.OnTextChanged += _ => Refresh();
        all.OnPressed += _ => { _selected.UnionWith(songs.Select(s => s.ID)); Save(); Refresh(); };
        clear.OnPressed += _ => { _selected.Clear(); Save(); Refresh(); };
        Refresh();
        window.OpenCentered();
    }
}
