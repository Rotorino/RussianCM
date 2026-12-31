using Content.Server.CMU14.Threats.Mobs.WorkingJoe;
using Content.Shared.Chat.Prototypes;
using Content.Shared.CMU14.Threats.Mobs.WorkingJoe;
using Robust.Shared.Audio;
using Robust.UnitTesting.Pool;

namespace Content.IntegrationTests.CMU14.Threats;

[TestFixture]
public sealed class WorkingJoeRussianVoiceTest
{
    [Test]
    public async Task JoeUsesRussianRecordings()
    {
        await using var pair = await PoolManager.GetServerClient();
        var server = pair.Server;
        var map = await pair.CreateTestMap();
        await server.WaitAssertion(() =>
        {
            var joe = server.EntMan.SpawnEntity("CMUMobWorkingJoeHostile", map.GridCoords);
            var voice = server.EntMan.GetComponent<WorkingJoeVoiceComponent>(joe);
            var npc = server.EntMan.GetComponent<CMUHostileWorkingJoeComponent>(joe);
            var russian = server.ProtoMan.Index(WorkingJoeVoiceComponent.RussianSounds).Sounds;
            var vocal = server.ProtoMan.Index<EmoteSoundsPrototype>("AU14WorkingJoeSounds").Sounds;
            var recordings = new HashSet<string>();
            Assert.That(russian.Count, Is.EqualTo(123));
            foreach (var (id, sound) in russian)
            {
                var emote = server.ProtoMan.Index(id);
                Assert.That(emote.Whitelist?.Tags?.Contains(voice.VoiceTag), Is.True, id.Id);
                Assert.That(emote.ChatMessages, Is.EqualTo(new[] { emote.Name }), id.Id);
                var path = ((SoundPathSpecifier) sound).Path;
                Assert.That(((SoundPathSpecifier) vocal[id]).Path, Is.EqualTo(path), id.Id);
                Assert.That(recordings.Add(path.ToString()), Is.True, id.Id);
            }

            foreach (var group in new[]
                     {
                         npc.IdleLines, npc.SpotLines, npc.InjuredLines, npc.XenoLines, npc.SynthLines,
                         npc.FireLines, npc.BurningLines, npc.RepairLines, npc.RepairDoneLines,
                         npc.RebootLines, npc.KillLines, npc.AttackLines, npc.AttackedLines, npc.SearchLines,
                     })
            {
                Assert.That(group, Is.Not.Empty);
                foreach (var id in group)
                    Assert.That(russian.ContainsKey(id), Is.True, id.Id);
            }

            Assert.That(voice.DeathSounds, Has.Count.EqualTo(1));
            var death = server.ProtoMan.Index<SoundCollectionPrototype>(voice.DeathSounds[0]);
            Assert.That(death.PickFiles, Has.Count.EqualTo(5));
            foreach (var path in death.PickFiles)
                Assert.That(recordings.Add(path.ToString()), Is.True);
            foreach (var path in recordings)
                Assert.That(path, Does.StartWith("/Audio/CMU14/WorkingJoe/ru/"));
            var system = server.System<WorkingJoeVoiceSystem>();
            Assert.That(system.TryPlayLine((joe, voice), "WorkingJoeHello"), Is.True);
            Assert.That(system.TryPlayLine((joe, voice), "CMUWorkingJoeLeaveTheVent"), Is.True);
            Assert.That(system.TryPlayLine((joe, voice), "CMUWorkingJoeLeaveTheVent", english: true), Is.False);
            Assert.That(system.TryPlayLine((joe, voice), "DanielAnotherArgument"), Is.False);
            Assert.That(system.TryPlayLine((joe, voice), "DanielAnotherArgument", english: true), Is.False);
        });

        await pair.CleanReturnAsync();
    }
}
