using System.Numerics;
using Content.Client.CMU14.Lighting;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CCVar;
using Content.Shared.CMU14.Lighting;
using Robust.Client.GameObjects;
using Robust.Shared.Configuration;
using Robust.Shared.ContentPack;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;
using Robust.Shared.Prototypes;
using Robust.Shared.Utility;
using SixLabors.ImageSharp.PixelFormats;
using ClientEye = Robust.Shared.Graphics.Eye;

namespace Content.IntegrationTests.CMU14.Lighting;

// CMU14 class: fixed outdoor lights use the actual lamp frame and the native power state.
[TestFixture]
public sealed class CinematicLightingFloodlightTest : GameTest
{
    [Test]
    public async Task OutdoorMasksCoverBothLampsAndExcludeTheStreetlightPost()
    {
        await Client.WaitAssertion(() =>
        {
            var resources = Client.ResolveDependency<IResourceManager>();
            Check("RMCLZFloodlight", "magical");
            Check("AU14Streetlight", "street_on");
            Check("RMCStreetlight", "street_on");

            void Check(string id, string state)
            {
                var entity = CProtoMan.Index<EntityPrototype>(id);
                var emitter = (CMUCinematicEmitterComponent) entity.Components["CMUCinematicEmitter"].Component;
                var profile = CProtoMan.Index(emitter.Profile);
                Assert.That(profile.RequireLight, Is.True, id);
                Assert.That(profile.Spill, Is.Positive, id);
                Assert.That(profile.EmissionMask, Is.Not.Null, id);
                var mask = CProtoMan.Index(profile.EmissionMask!.Value);
                var size = mask.FrameSize;
                var crop = mask.Region;
                using var file = resources.ContentFileRead(new ResPath($"{mask.Rsi}/{state}.png"));
                using var image = SixLabors.ImageSharp.Image.Load<Rgba32>(file);
                Assert.That(size.Y, Is.EqualTo(image.Height), id);
                if (state == "street_on")
                    Assert.That(crop.Y, Is.GreaterThan(0.5f), "The post and its red switch must not emit bloom.");
                else
                    Assert.That(profile.BeamCone, Is.False, "The fixed landing light faces all sides.");

                var left = 0;
                var right = 0;
                for (var x = (int) (crop.X * size.X); x < crop.Z * size.X; x++)
                for (var y = (int) (crop.Y * size.Y); y < crop.W * size.Y; y++)
                {
                    var pixel = image[x, size.Y - 1 - y];
                    var linear = Color.FromSrgb(new Color(pixel.R, pixel.G, pixel.B));
                    var brightness = linear.R * 0.2126f + linear.G * 0.7152f + linear.B * 0.0722f;
                    if (pixel.A < 128 || brightness < profile.Threshold + 0.08f)
                        continue;
                    if (x < size.X / 3)
                        left++;
                    if (x >= 2 * size.X / 3)
                        right++;
                }
                Assert.That(Math.Min(left, right), Is.GreaterThanOrEqualTo(6), id);
            }
        });
    }

    [Test]
    public async Task LandingLightFollowsServerPowerAndRestoresEmission()
    {
        var map = await Pair.CreateTestMap();
        NetEntity net = default;
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            net = SEntMan.GetNetEntity(SEntMan.SpawnEntity("RMCLZFloodlight", map.GridCoords));
        });
        try
        {
            foreach (var enabled in new[] { true, false, true })
            {
                await Server.WaitPost(() =>
                    SEntMan.System<SharedPointLightSystem>().SetEnabled(SEntMan.GetEntity(net), enabled));
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    var fixture = CEntMan.GetEntity(net);
                    var light = CEntMan.GetComponent<PointLightComponent>(fixture);
                    Assert.That(light.Enabled, Is.EqualTo(enabled), "The client must receive ship alert changes.");
                    var config = Client.ResolveDependency<IConfigurationManager>();
                    var original = config.GetCVar(CCVars.CMUCinematicLighting);
                    try
                    {
                        config.SetCVar(CCVars.CMUCinematicLighting, 3);
                        var coords = CEntMan.System<SharedTransformSystem>().GetMapCoordinates(fixture);
                        var sources = new List<CinematicLightSource>();
                        CEntMan.System<CinematicLightingSystem>().CollectSources(coords.MapId,
                            Box2.CenteredAround(coords.Position, new Vector2(20)),
                            new ClientEye { Position = coords }, sources);
                        Assert.That(sources.Exists(source => source.Uid == fixture), Is.EqualTo(enabled));
                    }
                    finally
                    {
                        config.SetCVar(CCVars.CMUCinematicLighting, original);
                    }
                });
            }
        }
        finally
        {
            await Server.WaitPost(() =>
            {
                SEntMan.DeleteEntity(SEntMan.GetEntity(net));
                Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
            });
        }
    }
}
