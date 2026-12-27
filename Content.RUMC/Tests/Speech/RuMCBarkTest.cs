using System.Linq;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RuMC14.Speech;
using Content.Shared.CCVar;
using Content.Shared.Chat;
using Content.Shared.Speech;
using Robust.Shared.Audio.Components;

namespace Content.IntegrationTests._RuMC14.Speech;

[TestFixture]
public sealed class RuMCBarkTest : GameTest
{
    [TestCase("Привет", true, true, "say.ogg")]
    [TestCase("Как слышно?", true, true, "ask.ogg")]
    [TestCase("Сюда!", true, true, "exclaim.ogg")]
    [TestCase("ТИШИНА", true, true, "exclaim.ogg")]
    [TestCase("Привет", false, true, null)]
    [TestCase("Привет", true, false, null)]
    public async Task SpeechRespectsListenerSettings(string message, bool barks, bool enabled, string? clip)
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
                speech.LastTimeSoundPlayed = TimeSpan.FromSeconds(-10);
                var before = AttachedSounds().Select(audio => audio.Owner).ToHashSet();
                SEntMan.EventBus.RaiseLocalEvent(speaker, new EntitySpokeEvent(speaker, message, null, null));
                var created = AttachedSounds().Where(audio => !before.Contains(audio.Owner)).ToArray();
                Assert.That(created, Has.Length.EqualTo(enabled ? 1 : 0));
                if (!enabled)
                    return;

#pragma warning disable RA0002
                var file = created[0].Comp.FileName;
#pragma warning restore RA0002
                if (clip == null)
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

        IEnumerable<Entity<AudioComponent>> AttachedSounds() =>
            SEntMan.QueryEntities<AudioComponent>()
                .Where(audio => SEntMan.GetComponent<TransformComponent>(audio.Owner).ParentUid == speaker);
    }
}
