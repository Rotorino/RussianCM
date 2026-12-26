using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage;
using Content.Shared.Trigger;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DArmoryItemTest : GameTest
{
    [Test]
    public async Task ReplicatedAppearanceSelectsTheOriginalArmoryFrames()
    {
        var map = await Pair.CreateTestMap();
        var items = new List<(EntityUid Id, NetEntity Net, string Owner)>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                foreach (var owner in new[]
                         {
                             "CMUGrenadeElectroshock",
                             "RMCGrenadeBlastM12",
                             "RMCGrenadeFlashBang",
                             "RMCGrenadeIncendiary",
                             "CMGrenadeFrag",
                             "CMGrenadeFragOld",
                             "RMCPacketGrenadeFlashBang",
                             "RMCPacketGrenadeSmokeFilled",
                             "CMUPacketGrenadeElectroshockFilled",
                             "AU14PacketGrenadeFragM12Filled",
                         })
                {
                    var id = SEntMan.SpawnAttachedTo(owner, map.GridCoords.Offset(new Vector2(3 * (items.Count % 3), 3 * (items.Count / 3))));
                    items.Add((id, SEntMan.GetNetEntity(id), owner));
                    Server.System<PvsOverrideSystem>().AddSessionOverride(id, ServerSession!);
                }
            });
            await CheckPose(false);
            await Server.WaitAssertion(() =>
            {
                var appearance = Server.System<SharedAppearanceSystem>();
                foreach (var item in items)
                {
                    if (item.Owner.Contains("Packet"))
                        appearance.SetData(item.Id, StorageVisuals.Open, true);
                    else
                        appearance.SetData(item.Id, TriggerVisuals.VisualState, TriggerVisualState.Primed);
                }
            });
            await CheckPose(true);
        }
        finally
        {
            await Server.WaitPost(() =>
            {
                foreach (var item in items)
                    SEntMan.DeleteEntity(item.Id);
            });
        }

        async Task CheckPose(bool changed)
        {
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray(), _ => null);
                foreach (var item in items)
                {
                    var uid = CEntMan.GetEntity(item.Net);

                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var turns = item.Owner == "RMCGrenadeIncendiary" ? 4 : 1;
                    for (var turn = 0; turn < turns; turn++)
                    {
                        var match = catalog.WithDirection(catalog.Resolve(item.Owner), turn * MathF.PI / 2);
                        Assert.That(match?.Exact, Is.True, item.Owner);
                        var model = match!.Value.Model;
                        var state = model.ReferenceState!;
                        if (changed)
                            state = item.Owner.Contains("Packet") ? state + "_e" : "primed";
                        Assert.That(model.ReferenceDirection ?? 0, Is.EqualTo(new[] { 0, 2, 1, 3 }[turn]), item.Owner);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, item.Owner);
                        Assert.That(model.SpriteStates[state].Frames.Any(frame => ReferenceEquals(frame.Parts, parts)),
                            Is.True, item.Owner + " " + state);
                    }
                }
            });
        }
    }
}
