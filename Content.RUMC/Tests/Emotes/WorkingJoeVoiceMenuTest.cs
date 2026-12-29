using Content.Client.CMU14.Threats.Mobs.WorkingJoe;
using Content.IntegrationTests.Tests.Interaction;
using Content.Shared.Chat.Prototypes;
using Content.Shared.CMU14.Threats.Mobs.WorkingJoe;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Audio;
using Robust.Shared.Audio.Components;
using Robust.Shared.ContentPack;
using Robust.Shared.Prototypes;

namespace Content.IntegrationTests.CMU14.Threats;

public sealed class WorkingJoeVoiceMenuTest : InteractionTest
{
    private static readonly ProtoId<EmotePrototype> Hello = "WorkingJoeHello";
    private static readonly ProtoId<SoundCollectionPrototype> EnglishHello = "AU14WorkingJoeHello";

    protected override string PlayerPrototype => "AU14MobWorkingJoeGOVFOR";

    [Test]
    public async Task JoeCanPlayBothRecordingsOfTheSameLine()
    {
        var window = await OpenMenu();
        var lines = window.FindControl<BoxContainer>("LineList");
        var english = window.FindControl<CheckBox>("EnglishRecordings");
        var hello = LineName(Hello);
        var russianOnly = LineName("CMUWorkingJoeLeaveTheVent");
        var englishOnly = LineName("WorkingJoeADisturbance");
        var russianSound = (SoundPathSpecifier) SProtoMan.Index(WorkingJoeVoiceComponent.RussianSounds).Sounds[Hello];
        var englishSounds = SProtoMan.Index(EnglishHello).PickFiles;

        bool HasLine(string text) => TryGetControlFromChildren<Button>(b => b.Text == text, lines, out _);
        Button Greeting() => GetControlFromChildren<Button>(b => b.Text == hello, lines);

        Assert.That(english.Pressed, Is.False);
        Assert.That(HasLine(russianOnly), Is.True);
        Assert.That(HasLine(englishOnly), Is.False);
        await PlayAndCheck(Greeting(), [russianSound.Path]);

        await ClickControl(english);
        Assert.That(HasLine(russianOnly), Is.False);
        Assert.That(HasLine(englishOnly), Is.True);
        await PlayAndCheck(Greeting(), englishSounds);

        await ClickControl(GetControlFromChildren<Button>(b => b.Name == "WorkingJoeVoiceRecentButton", window));
        await ClickControl(english);
        var recent = lines.Children.Select(row => row.Children.OfType<Button>().Last()).ToArray();
        Assert.That(recent, Has.Length.EqualTo(2));
        Assert.That(recent[0].Text, Is.Not.EqualTo(recent[1].Text));
        await PlayAndCheck(recent[0], englishSounds);
    }

    [Test]
    public async Task AddingEnglishRecordingKeepsExistingFavorites()
    {
        var data = Client.ResolveDependency<IResourceManager>().UserData;
        var path = new ResPath("/working_joe_voice_favorites.txt");
        data.TryReadAllText(path, out var previous);
        try
        {
            // A paired line and an English-only line saved before the two versions could coexist.
            data.WriteAllText(path, "WorkingJoeHello\nWorkingJoeADisturbance");
            var window = await OpenMenu();
            var lines = window.FindControl<BoxContainer>("LineList");
            var loc = Client.ResolveDependency<ILocalizationManager>();
            var hello = LineName(Hello);
            await ClickControl(window.FindControl<CheckBox>("EnglishRecordings"));
            var greeting = GetControlFromChildren<Button>(b => b.Text == hello, lines);
            var star = GetControlFromChildren<Button>(b => b != greeting, greeting.Parent!);
            Assert.That(star.ToolTip, Is.EqualTo(loc.GetString("working-joe-voice-favorite-add")));
            await ClickControl(star);
            await ClickControl(GetControlFromChildren<Button>(b => b.Name == "WorkingJoeVoiceFavoritesButton", window));
            await ClickControl(window.FindControl<CheckBox>("EnglishRecordings"));
            var favorites = lines.Children.Select(row => row.Children.OfType<Button>().Last().Text).ToArray();
            Assert.That(favorites, Has.Length.EqualTo(3));
            Assert.That(favorites, Is.Unique);
            Assert.That(favorites.Count(text => text.Contains(hello)), Is.EqualTo(2));
        }
        finally
        {
            if (previous == null)
                data.Delete(path);
            else
                data.WriteAllText(path, previous);
        }
    }

    private string LineName(ProtoId<EmotePrototype> id)
        => Client.ResolveDependency<ILocalizationManager>().GetString(CProtoMan.Index(id).Name);

    private async Task<WorkingJoeVoiceWindow> OpenMenu()
    {
        await Server.WaitAssertion(() =>
            Assert.That(SUiSys.TryOpenUi(SPlayer, WorkingJoeVoiceUiKey.Key, SPlayer), Is.True));
        await Pair.RunUntilSynced();
        return GetWindow<WorkingJoeVoiceWindow>();
    }

    private async Task PlayAndCheck(Button button, IReadOnlyCollection<ResPath> recordings)
    {
        var before = SEntMan.QueryEntities<AudioComponent>().Select(audio => audio.Owner).ToHashSet();
        await ClickControl(button);
        await RunTicks(3);
        await Server.WaitAssertion(() =>
        {
            var played = SEntMan.QueryEntities<AudioComponent>()
                .Where(audio => !before.Contains(audio.Owner))
                .Where(audio => Server.Transform(audio.Owner).ParentUid == SPlayer)
                .Select(audio => new ResPath(audio.Comp.FileName))
                .ToArray();
            Assert.That(played, Has.Length.EqualTo(1));
            Assert.That(recordings, Does.Contain(played[0]));
        });
    }
}
