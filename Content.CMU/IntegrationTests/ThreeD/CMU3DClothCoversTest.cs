using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DClothCoversTest : GameTest
{
    [Test]
    public async Task DroppedCoversUseTheStockIcon()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            foreach (var suffix in new[] { "NettingJungle", "NettingUrban", "NettingDesert", "RainCover", "RainCoverUrban" })
            {
                var owner = "RMCHelmetGarb" + suffix;
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var model = catalog.Resolve(owner)!.Value.Model;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo("icon:0"));
                    Assert.That(parts.Count, Is.InRange(1, 128));
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [Test]
    public void FoldBridgesRaisedTrimAndDropsToTheDesk()
    {
        var parts = new List<CMU3DSceneBox>
        {
            new(new Vector3(0, 0, .881f), new Vector3(.1f, .1f, .01f), 0, Color.White),
            new(new Vector3(.2f, 0, .881f), new Vector3(.1f, .1f, .01f), 0, Color.White),
        };
        CMU3DLiveSceneSystem.SettleNetting(parts, [0, 1],
        [
            new(new Vector3(0, 0, .81f), new Vector3(.5f, .5f, .05f), 0, Color.White),
            new(new Vector3(0, 0, .8645f), new Vector3(.05f, .05f, .0045f), 0, Color.White),
        ]);
        Assert.That(parts[0].Center.Z - parts[0].HalfSize.Z, Is.EqualTo(.871f).Within(.00001));
        Assert.That(parts[1].Center.Z - parts[1].HalfSize.Z, Is.EqualTo(.862f).Within(.00001));
    }
}
