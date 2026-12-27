using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Shared.Prototypes;
using Robust.Client.ResourceManagement;
using Robust.Shared.Utility;
using Serilog.Events;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;
using System.Numerics;

namespace Content.IntegrationTests.CMU14.ThreeD;

/// <summary>Exercises the actual resource loader, including vector/color deserialization and source IDs.</summary>
[TestFixture]
public sealed class CMU3DModelLoadingTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Fresh = true, Dirty = true };

    [Test]
    public async Task OptionalLibraryLoadsOnlyOnClientAndCanReloadAfterPrototypeReset()
    {
        await Client.WaitAssertion(() =>
        {
            Assert.That(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), Is.Empty,
                "Joining in 2D must not parse or retain optional model geometry.");
            var library = Client.ResolveDependency<CMU3DModelLibrary>();
            using var lease = library.AcquireWorld();
            Validate(CProtoMan);
            var table = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapCMTableWooden");
            bool Supports(int mask, float x, float y)
            {
                var patches = new List<CMU3DSceneSurface>();
                CMU3DScenePlacement.CollectSurfaces(table, new EntityUid(1), Vector2.Zero, 0, patches,
                    CMU3DSceneLayout.CornerParts(table, mask));
                return patches.Any(patch => x >= patch.Min.X && x <= patch.Max.X && y >= patch.Min.Y &&
                    y <= patch.Max.Y && Math.Abs(patch.Max.Z - .86f) < .0001f);
            }
            Assert.That(Supports(0, .23401f, .356678f), Is.True, "Hybrisa coffee on an isolated wooden table");
            Assert.That(Supports(8, -.440056f, .084246f), Is.True, "Lament pen on a joined western edge");
            Assert.That(Supports(0, -.440056f, .084246f), Is.False, "Removing the western neighbor exposes the gap");
            var resources = Client.ResolveDependency<IResourceCache>();
            var surfaces = CMU3DSceneSurfaces.Load(CProtoMan, resources);
            // A floor and a model can share a packed ID without sharing pixels.
            var modelsBySlot = CProtoMan.EnumeratePrototypes<CMU3DSurfacePrototype>()
                .ToDictionary(surface => surface.AtlasIndex);
            Assert.That(surfaces.SampleTile(surfaces.EmptyFloor, Vector2.Zero).A, Is.Zero);
            // Aliases share the underlying art even when no average-color material was authored.
            var shale = CProtoMan.Index<Content.Shared.Maps.ContentTileDefinition>("CMUPlanetShaleLament");
            for (byte variant = 0; variant < shale.Variants; variant++)
                Assert.That(surfaces.FloorFrame(shale.Sprite!.Value, variant), Is.Not.Zero, $"Shale variant {variant}");
            var sharedSlotChecked = false;
            var arrowSlots = new HashSet<ushort>();
            foreach (var direction in new[] { "east", "north", "south", "west" })
            {
                var sprite = new ResPath($"/Textures/_RMC14/Tiles/corsat/arrow_{direction}.png");
                var frame = surfaces.FloorFrame(sprite, 0);
                Assert.That(frame, Is.Not.Zero, direction);
                Assert.That(arrowSlots.Add(frame), Is.True, direction);
                if (modelsBySlot.TryGetValue(frame, out var modelSurface))
                {
                    using var modelStream = resources.ContentFileRead(modelSurface.Texture);
                    using var modelImage = Image.Load<Rgba32>(modelStream);
                    var center = new Vector2(.5f, .5f);
                    Assert.That(surfaces.Sample(frame, center),
                        Is.EqualTo(modelImage[modelImage.Width / 2, modelImage.Height / 2]));
                    sharedSlotChecked = true;
                }
                using var stream = resources.ContentFileRead(sprite);
                using var image = Image.Load<Rgba32>(stream);
                for (var y = 0; y < image.Height; y++)
                for (var x = 0; x < image.Width; x++)
                {
                    var uv = new Vector2((x + .5f) / image.Width, (y + .5f) / image.Height);
                    Assert.That(surfaces.SampleTile(frame, uv), Is.EqualTo(image[x, y]), $"{direction} ({x}, {y})");
                }
            }
            Assert.That(sharedSlotChecked, Is.True, "Exercise simultaneous model and floor lookups for one ID.");
            Assert.That(CProtoMan.EnumeratePrototypes<CMU3DEquipmentPosePrototype>(), Is.Empty,
                "The live renderer uses mob sprites and does not need attachment definitions.");
            var model = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().First();
            lease.EnsureLoaded();
            Assert.That(CProtoMan.Index<CMU3DModelPrototype>(model.ID), Is.SameAs(model),
                "Repeated opt-ins must reuse the parsed library.");

            // CMU ignores map definitions on clients. Reset re-registers the shared
            // kind and logs this existing warning; all other loader warnings still fail.
            bool IgnoredMapWarning(string sawmill, LogEvent message) =>
                sawmill == "proto" && message.Level == LogEventLevel.Warning &&
                message.RenderMessage() == "Registering an ignored prototype Content.Shared.Maps.GameMapPrototype";
            Pair.ClientLogHandler.JudgeLog += IgnoredMapWarning;
            try
            {
                CProtoMan.Reset();
            }
            finally
            {
                Pair.ClientLogHandler.JudgeLog -= IgnoredMapWarning;
            }
            lease.EnsureLoaded();
            Validate(CProtoMan);
            Assert.That(CProtoMan.Index<CMU3DModelPrototype>(model.ID), Is.Not.SameAs(model),
                "Replay/prototype resets must not leave the loader believing removed models are still available.");
        });
        await Server.WaitAssertion(() =>
            Assert.That(SProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), Is.Empty,
                "A client's 3D opt-in must not load presentation geometry on the shared server."));
    }

    [Test]
    public async Task WorkbenchAndWorldViewReleaseOnlyTheirOwnLibraries()
    {
        await Client.WaitAssertion(() =>
        {
            var library = Client.ResolveDependency<CMU3DModelLibrary>();
            var preview = CEntMan.System<CMU3DPreviewSystem>();
            var world = library.AcquireWorld();
            try
            {
                preview.Open();
                var equipment = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().First(model => model.EquipmentOnly).ID;
                world.Dispose();
                Assert.That(preview.Open(equipment), Is.True,
                    "Closing a world view must leave the open workbench's models usable.");
                preview.Close();
                Assert.That(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), Is.Empty);
                Assert.That(CProtoMan.TryGetMapping<CMU3DModelPrototype>(equipment, out _), Is.False,
                    "Unload must remove parsed YAML as well as deserialized prototypes.");

                world = library.AcquireWorld();
                var model = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().First();
                preview.Open(equipment);
                preview.Close();
                Assert.That(CProtoMan.EnumeratePrototypes<CMU3DEquipmentPosePrototype>(), Is.Empty,
                    "Closing the workbench should release equipment data even while world rendering remains active.");
                Assert.That(CProtoMan.TryGetMapping<CMU3DModelPrototype>(equipment, out _), Is.False);
                world.EnsureLoaded();
                Assert.That(CProtoMan.Index<CMU3DModelPrototype>(model.ID), Is.SameAs(model),
                    "Releasing equipment must not unload or reparse the world's library.");
                world.Dispose();
                Assert.That(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), Is.Empty);
                Assert.That(CProtoMan.EnumeratePrototypes<CMU3DSurfacePrototype>(), Is.Empty);
                Assert.That(CProtoMan.EnumeratePrototypes<CMU3DTileMaterialPrototype>(), Is.Empty);
            }
            finally
            {
                preview.Close();
                world.Dispose();
            }
        });
    }

    private static void Validate(IPrototypeManager prototypes)
    {
        var count = 0;
        var slots = new HashSet<ushort>();
        foreach (var surface in prototypes.EnumeratePrototypes<CMU3DSurfacePrototype>())
        {
            Assert.That(surface.AtlasIndex, Is.InRange(1, CMU3DSurfacePrototype.MaximumAtlasIndex), surface.ID);
            Assert.That(slots.Add(surface.AtlasIndex), Is.True, $"{surface.ID}: duplicate atlas slot");
        }
        foreach (var model in prototypes.EnumeratePrototypes<CMU3DModelPrototype>())
        {
            count++;
            Assert.That(model.Label, Is.Not.Empty, model.ID);
            Assert.That(model.Status, Is.AnyOf("draft", "reviewed"), model.ID);
            Assert.That(model.Parts.Count, Is.InRange(1, model.EquipmentOnly ? 512 : 128), model.ID);
            if (model.EquipmentOnly)
            {
                Assert.That(model.SourcePrototypes, Is.Empty, model.ID);
                Assert.That(model.RandomSpritePrototypes, Is.Empty, model.ID);
            }
            foreach (var part in model.Parts)
            {
                Assert.That(part.Valid, Is.True, $"{model.ID}: {part.Label}");
                if (part.Surface is { } surface)
                    Assert.That(prototypes.HasIndex(surface), Is.True, $"{model.ID}: missing surface {surface}");
            }
            foreach (var source in model.SourcePrototypes)
                Assert.That(prototypes.HasIndex<EntityPrototype>(source), Is.True, $"{model.ID}: missing source {source}");
            // A state can borrow artwork from an abstract parent such as BaseCargoPallet.
            // Exact spawnable bindings above still require an indexed entity prototype.
            if (model.ReferencePrototype is { } reference)
                Assert.That(prototypes.HasMapping<EntityPrototype>(reference), Is.True,
                    $"{model.ID}: missing state art reference {reference}");
            if (model.AlternateDoorModel is { } alternateId)
            {
                Assert.That(prototypes.TryIndex(alternateId, out var alternate), Is.True, $"{model.ID}: missing alternate pose");
                Assert.That(alternate!.DoorState, Is.Not.EqualTo(model.DoorState), model.ID);
                Assert.That(alternate.AlternateDoorModel?.Id, Is.EqualTo(model.ID), model.ID);
                Assert.That(model.ReferenceRsi, Is.Not.Null.And.Not.Empty, model.ID);
                Assert.That(model.ReferenceState, Is.Not.Null.And.Not.Empty, model.ID);
            }
            if (model.AlternateFoldModel is { } alternateFoldId)
            {
                Assert.That(prototypes.TryIndex(alternateFoldId, out var alternate), Is.True, $"{model.ID}: missing fold pose");
                Assert.That(alternate!.Folded, Is.Not.EqualTo(model.Folded), model.ID);
                Assert.That(alternate.AlternateFoldModel?.Id, Is.EqualTo(model.ID), model.ID);
                Assert.That(model.ReferenceRsi, Is.Not.Null.And.Not.Empty, model.ID);
                Assert.That(model.ReferenceState, Is.Not.Null.And.Not.Empty, model.ID);
            }
        }
        Assert.That(count, Is.GreaterThan(0), "The CMU resource mount must include the model library.");
    }

}
