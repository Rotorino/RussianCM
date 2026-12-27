using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Stacks;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DGroundStackTest : GameTest
{
    [Test]
    public async Task HandfulsFollowReplicatedCounts()
    {
        var map = await Pair.CreateTestMap();
        var stacks = new List<(EntityUid Id, NetEntity Net, string Owner, string Prefix)>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                foreach (var (owner, prefix) in new[]
                         {
                             ("CMShellShotgunBeanbag", "beanbag_slug_"),
                             ("CMShellShotgunBuckshot", "buckshot_shell_"),
                             ("CMShellShotgunBuckshot1", "buckshot_shell_"),
                             ("CMShellShotgunFlechette", "flechette_shell_"),
                             ("CMShellShotgunIncendiary", "incendiary_slug_"),
                             ("CMShellShotgunIncendiaryBuckshot", "incen_buckshot_"),
                             ("CMShellShotgunSlugs", "slug_shell_"),
                         })
                {
                    var id = SEntMan.SpawnAttachedTo(owner, map.GridCoords.Offset(new Vector2(stacks.Count, 0)));
                    var source = SEntMan.GetComponent<StackComponent>(id);
                    stacks.Add((id, SEntMan.GetNetEntity(id), owner, prefix));
                    Assert.That(source.Count, Is.EqualTo(5), owner);
                    Server.System<PvsOverrideSystem>().AddSessionOverride(id, ServerSession!);
                }
            });
            for (var n = 5; n > 0; n--)
            {
                var count = n;
                if (count < 5)
                {
                    await Server.WaitPost(() =>
                    {
                        foreach (var stack in stacks)
                            Server.System<Content.Server.Stack.StackSystem>().SetCount(stack.Id, count);
                    });
                }

                await Pair.RunTicksSync(15);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                    var scene = Client.System<CMU3DLiveSceneSystem>();
                    foreach (var stack in stacks)
                    {
                        var entity = CEntMan.GetEntity(stack.Net);
                        var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DHandful" + stack.Owner);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(entity);
                        var state = stack.Prefix + count;
                        Assert.That(CEntMan.GetComponent<StackComponent>(entity).Count, Is.EqualTo(count));
                        Assert.That(sprite.AllLayers.Single(layer => layer.Visible).RsiState.Name, Is.EqualTo(state));
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, stack.Owner);
                        Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
                    }
                });
            }
        }
        finally
        {
            await Server.WaitPost(() =>
            {
                foreach (var stack in stacks)
                    SEntMan.DeleteEntity(stack.Id);
            });
        }
    }

    [Test]
    public async Task CargoUsesEachOwnersOriginalLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var cargo = models.Where(m => m.ID.StartsWith("CMU3DMapCargoCMU", StringComparison.Ordinal)).ToArray();
            Assert.That(cargo, Has.Length.EqualTo(33));
            foreach (var model in cargo)
            {
                var owner = model.SourcePrototypes.Single();
                var match = catalog.Resolve(owner)!.Value;
                Assert.That(match.Exact, Is.True, owner);
                Assert.That(match.Model.ID, Is.EqualTo(model.ID), owner);
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var state = sprite.AllLayers.Single(layer => layer.Visible).RsiState.Name!;
                    Assert.That(state, Is.EqualTo(model.ReferenceState), owner);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}
