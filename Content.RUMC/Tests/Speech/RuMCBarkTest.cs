using System.Linq;
using Content.Client.Options.UI.Tabs;
using Content.IntegrationTests.Fixtures;
using Content.Server.Chat.Systems;
using Content.Shared._RuMC14.Speech;
using Content.Shared.CCVar;
using Content.Shared.Chat;
using Content.Shared.Speech;
using Robust.Client.UserInterface;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Audio.Components;

namespace Content.IntegrationTests._RuMC14.Speech;

[TestFixture]
public sealed class RuMCBarkTest : GameTest
{
    [Test]
    public async Task BarksRequireChatSpeechSounds()
    {
        await Client.WaitAssertion(() =>
        {
            using var tab = new CmuTab();
            var speech = tab.FindControl<CheckBox>("ChatSpeechSoundsCheckBox");
            var barks = tab.FindControl<CheckBox>("HullrotBarksCheckBox");
            Assert.That(barks.Disabled, Is.EqualTo(!speech.Pressed));
            barks.Pressed = true;
            speech.Pressed = false;
            tab.Control.ValueChanged();
            Assert.That(barks.Disabled, Is.True);
            speech.Pressed = true;
            tab.Control.ValueChanged();
            Assert.That(barks.Disabled, Is.False);
            Assert.That(barks.Pressed, Is.True);
            tab.Control.ReloadValues();
            Assert.That(barks.Disabled, Is.EqualTo(!speech.Pressed));
        });
    }

    [TestCase("Привет", true, true, "say.ogg")]
    [TestCase("Как слышно?", true, true, "ask.ogg")]
    [TestCase("Сюда!", true, true, "exclaim.ogg")]
    [TestCase("ТИШИНА", true, true, "exclaim.ogg")]
    [TestCase("Привет", false, true, null)]
    [TestCase("Привет", true, false, null)]
    [TestCase("Hello", true, true, "say.ogg", "CMUHumanFemale")]
    [TestCase("Hello", true, true, null, "Xenonid")]
    public async Task SpeechRespectsListenerSettings(string message, bool barks, bool enabled, string? clip,
        string voice = "CMUHumanMale")
    {
        var map = await Pair.CreateTestMap();
        var previousBody = ServerSession!.AttachedEntity;
        var previousBarks = Client.CfgMan.GetCVar(RuMCBarkCVars.HullrotBarks);
        var previousSounds = Client.CfgMan.GetCVar(CCVars.ChatSpeechSounds);
        EntityUid speaker = default;
        try
        {
            await Client.WaitPost(() =>
            {
                Client.CfgMan.SetCVar(RuMCBarkCVars.HullrotBarks, barks);
                Client.CfgMan.SetCVar(CCVars.ChatSpeechSounds, enabled);
            });
            await Server.WaitPost(() =>
            {
                speaker = SEntMan.SpawnAtPosition("MobHuman", map.GridCoords);
                Server.PlayerMan.SetAttachedEntity(ServerSession!, speaker);
            });
            await Pair.RunUntilSynced();
            await Server.WaitAssertion(() =>
            {
                var speech = SEntMan.GetComponent<SpeechComponent>(speaker);
                speech.SpeechSounds = voice;
                speech.LastTimeSoundPlayed = TimeSpan.FromSeconds(-10);
                var before = AttachedSounds(speaker).Select(audio => audio.Owner).ToHashSet();
                Server.System<ChatSystem>().TrySendInGameICMessage(speaker, message, InGameICChatType.Speak,
                    hideChat: false);
                var created = AttachedSounds(speaker).Where(audio => !before.Contains(audio.Owner)).ToArray();
                Assert.That(created, Has.Length.EqualTo(enabled ? 1 : 0));
                if (!enabled)
                    return;

#pragma warning disable RA0002
                var file = created[0].Comp.FileName;
#pragma warning restore RA0002
                if (voice == "Xenonid")
                    Assert.That(file, Does.Contain("/Voice/Xeno/alien_talk"));
                else if (clip == null)
                    Assert.That(file, Does.Not.Contain("/Barks/"));
                else
                    Assert.That(file, Does.EndWith("/Barks/" + clip));
            });
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.CfgMan.SetCVar(RuMCBarkCVars.HullrotBarks, previousBarks);
                Client.CfgMan.SetCVar(CCVars.ChatSpeechSounds, previousSounds);
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(ServerSession!, previousBody));
            if (speaker.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(speaker);
        }
    }

    [Test]
    public async Task ListenersReceiveOnlyTheirSelectedSpeechSound()
    {
        var map = await Pair.CreateTestMap();
        var previousBody = ServerSession!.AttachedEntity;
        var previousBarks = Client.CfgMan.GetCVar(RuMCBarkCVars.HullrotBarks);
        var previousSounds = Client.CfgMan.GetCVar(CCVars.ChatSpeechSounds);
        var ordinarySession = await Server.AddDummySession();
        EntityUid speaker = default;
        EntityUid barkListener = default;
        EntityUid ordinaryListener = default;
        try
        {
            await Client.WaitPost(() =>
            {
                Client.CfgMan.SetCVar(CCVars.ChatSpeechSounds, true);
                Client.CfgMan.SetCVar(RuMCBarkCVars.HullrotBarks, true);
            });
            await Server.WaitPost(() =>
            {
                speaker = SEntMan.SpawnAtPosition("MobHuman", map.GridCoords);
                barkListener = SEntMan.SpawnAtPosition("MobHuman", map.GridCoords);
                ordinaryListener = SEntMan.SpawnAtPosition("MobHuman", map.GridCoords);
                Server.PlayerMan.SetAttachedEntity(ServerSession!, barkListener);
                Server.PlayerMan.SetAttachedEntity(ordinarySession, ordinaryListener);
            });
            await Pair.RunUntilSynced();
            await Server.WaitAssertion(() =>
            {
                var speech = SEntMan.GetComponent<SpeechComponent>(speaker);
                speech.SpeechSounds = "CMUHumanFemale";
                speech.LastTimeSoundPlayed = TimeSpan.FromSeconds(-10);
                var before = AttachedSounds(speaker).Select(audio => audio.Owner).ToHashSet();
                SEntMan.EventBus.RaiseLocalEvent(speaker, new EntitySpokeEvent(speaker, "Hello", null, null));
                var created = AttachedSounds(speaker).Where(audio => !before.Contains(audio.Owner)).ToArray();
                Assert.That(created, Has.Length.EqualTo(2));
#pragma warning disable RA0002
                var bark = created.Single(audio => audio.Comp.FileName.EndsWith("/Barks/say.ogg", StringComparison.Ordinal));
                var ordinary = created.Single(audio => audio.Comp.FileName.EndsWith("/human_female_speak.ogg", StringComparison.Ordinal));
                Assert.That(bark.Comp.IncludedEntities, Is.EquivalentTo(new[] { barkListener }));
                Assert.That(ordinary.Comp.IncludedEntities, Is.EquivalentTo(new[] { ordinaryListener }));
#pragma warning restore RA0002
            });
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.CfgMan.SetCVar(RuMCBarkCVars.HullrotBarks, previousBarks);
                Client.CfgMan.SetCVar(CCVars.ChatSpeechSounds, previousSounds);
            });
            await Server.WaitPost(() =>
            {
                Server.PlayerMan.SetAttachedEntity(ServerSession!, previousBody);
                Server.PlayerMan.SetAttachedEntity(ordinarySession, null);
            });
            await Server.RemoveDummySession(ordinarySession);
            foreach (var entity in new[] { speaker, barkListener, ordinaryListener })
            {
                if (entity.IsValid())
                    await Pair.DeleteEntityTreeLeafFirst(entity);
            }
        }
    }

    private IEnumerable<Entity<AudioComponent>> AttachedSounds(EntityUid speaker) =>
        SEntMan.QueryEntities<AudioComponent>()
            .Where(audio => SEntMan.GetComponent<TransformComponent>(audio.Owner).ParentUid == speaker);
}
