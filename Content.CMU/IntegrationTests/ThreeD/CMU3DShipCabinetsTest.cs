using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Prototypes;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DShipCabinetsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public Task ClothingLayersFollowTheStockCabinet() => CheckCabinets(["Clothing", "Police"], 13);

    [Test]
    public Task GearLayersFollowTheStockCabinet() => CheckCabinets([
        "MedicalGear",
        "CombatTechnicianGear",
        "FireteamLeaderGear",
        "Gear",
        "SmartGunOperatorGear",
        "SpecialistGear",
        "MedicalEquipment",
        "Intel",
        "RequisitionsAmmo"], 12);

    [Test]
    public async Task ServiceCabinetsFollowStockTiming()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            foreach (var suffix in new[] { "Attachments", "CargoAmmo", "CargoGuns", "CargoAttachments", "Medical", "MedicalRaisedDeck", "MedicalInset" })
            {
                var model = CProtoMan.Index(new ProtoId<CMU3DModelPrototype>("CMU3DShipColMarTech" + suffix));
                var uid = CEntMan.Spawn(model.ReferencePrototype!, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    foreach (var (state, pose) in model.SpriteStates)
                    {
                        if (state == "off")
                            continue;
                        sprites.LayerSetRsiState((uid, sprite), 1, state);
                        var time = 0f;
                        for (var frame = 0; frame < pose.Frames.Count; frame++)
                        {
                            var delay = pose.Delays[frame];
                            sprites.LayerSetAnimationTime((uid, sprite), 1, time + delay / 2);
                            Assert.That(scene.TryCaseOverlay(uid, sprite, model, 1, "off", null, out var parts, out var key), Is.True, suffix);
                            Assert.That(key, Is.EqualTo($"{state}:{frame}"), suffix);
                            Assert.That(parts, Is.SameAs(pose.Frames[frame].Parts));
                            time += delay;
                        }
                    }
                    sprites.LayerSetVisible((uid, sprite), 1, false);
                    Assert.That(scene.TryCaseOverlay(uid, sprite, model, 1, "off", null, out _, out var closed), Is.True);
                    Assert.That(closed, Is.EqualTo("off:0"));
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    private async Task CheckCabinets(string[] suffixes, int count)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var tested = 0;
            foreach (var suffix in suffixes)
            {
                var model = CProtoMan.Index(new ProtoId<CMU3DModelPrototype>("CMU3DShipColMarTech" + suffix));
                foreach (var source in model.SourcePrototypes)
                {
                    var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                    try
                    {
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        foreach (var open in new[] { true, false, true })
                        {
                            sprites.LayerSetVisible((uid, sprite), 1, open);
                            Assert.That(scene.TryCaseOverlay(uid, sprite, model, 1, "off", null, out var parts, out var key), Is.True);
                            var expected = open ? "base" : "off";
                            Assert.That(key, Is.EqualTo(expected + ":0"));
                            Assert.That(parts, Is.SameAs(model.SpriteStates[expected].Frames[0].Parts));
                        }
                        sprites.LayerSetRsiState((uid, sprite), 1, "broken");
                        Assert.That(scene.TryCaseOverlay(uid, sprite, model, 1, "off", null, out _, out _), Is.False);
                        tested++;
                    }
                    finally
                    {
                        CEntMan.DeleteEntity(uid);
                    }
                }
            }
            Assert.That(tested, Is.EqualTo(count));
        });
    }
}
