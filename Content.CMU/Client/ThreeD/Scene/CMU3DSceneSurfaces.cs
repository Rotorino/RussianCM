using System.IO;
using System.IO.Compression;
using System.Numerics;
using System.Linq;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Maps;
using Robust.Client.ResourceManagement;
using Robust.Client.Utility;
using Robust.Shared.Prototypes;
using Robust.Shared.Utility;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Unfiltered source pixels and identical CPU/GPU cutout sampling. No world queries.</summary>
public sealed class CMU3DSceneSurfaces
{
    public const int MaximumImageSize = 256;
    public const int Maximum = CMU3DSurfacePrototype.MaximumAtlasIndex;
    public const int InfoWidth = 4096;
    // The packed scene already distinguishes floor projections from model art.
    // Give each its full 16-bit range without changing a single packed scene field.
    private const int TileOffset = Maximum + 1;
    private const int OriginOffset = 2 * TileOffset;
    public const int InfoHeight = 2 * OriginOffset / InfoWidth;
    private readonly Rgba32[] _information = new Rgba32[InfoWidth * InfoHeight];
    private readonly Dictionary<int, (int Width, int Height, Rgba32[] Pixels)> _images = [];
    private readonly Dictionary<int, Vector2i> _origins = [];
    private readonly Dictionary<string, ushort> _intakeFaces = [];
    internal ushort IntakeSurface(string label, ushort original) => _intakeFaces.GetValueOrDefault(label, original);
    private readonly Dictionary<ResPath, ushort[]> _floorFrames = [];
    private readonly Dictionary<(ResPath, int), ushort> _edgeFrames = [];
    public ushort EmptyFloor { get; private set; }
    private Vector2i _size = Vector2i.One;

    public Vector2i Size
    {
        get
        {
            if (_origins.Count != _images.Count)
                Pack();
            return _size;
        }
    }

    public int Width => Size.X;
    public int Height => Size.Y;
    public Rgba32[] Information
    {
        get
        {
            if (_origins.Count != _images.Count)
                Pack();
            return _information;
        }
    }

    private void Pack()
    {
        var area = _images.Values.Sum(image => (long) image.Width * image.Height);
        var target = Math.Max((int) Math.Ceiling(Math.Sqrt(area)), _images.Values.Max(image => image.Width));
        var width = 1;
        while (width < target)
            width *= 2;

        var x = 0;
        var y = 0;
        var rowHeight = 0;
        foreach (var (index, image) in _images.OrderByDescending(pair => pair.Value.Height).ThenBy(pair => pair.Key))
        {
            if (x + image.Width > width)
            {
                x = 0;
                y += rowHeight;
                rowHeight = 0;
            }
            _origins[index] = new Vector2i(x, y);
            // The top half contains dimensions and presence. The bottom half contains 16-bit pixel origins.
            _information[OriginOffset + index - 1] = new Rgba32((byte) x, (byte) (x >> 8), (byte) y, (byte) (y >> 8));
            rowHeight = Math.Max(rowHeight, image.Height);
            x += image.Width;
        }
        _size = new Vector2i(width, y + rowHeight);
    }

    public void Add(ushort index, int width, int height, Rgba32[] pixels)
        => AddImage(index, width, height, pixels);

    private void AddImage(int index, int width, int height, Rgba32[] pixels)
    {
        if (index == 0 || _images.ContainsKey(index) || width is < 1 or > MaximumImageSize || height is < 1 or > MaximumImageSize || pixels.Length != width * height)
            throw new ArgumentException("Surface images need unique nonzero slots and bounded pixel dimensions.");
        _images.Add(index, (width, height, pixels));
        _information[index - 1] = new Rgba32((byte) (width - 1), (byte) (height - 1), 0, 255);
    }

    private static bool PreservesModelAlpha(string id) =>
        id.StartsWith("CMU3DPortableAlpha", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DTrapAlpha", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlanetGroundcoverSurface", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlanetMineralsSurface", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlanetPlantersSurface", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlanetShrubsSurface", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlanetSpecimensSurface", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlanetTreesSurface", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlanetVasesSurface", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DPlatformEdgeArt", StringComparison.Ordinal) ||
        id == "CMU3DReduxSurface3936";

    public static CMU3DSceneSurfaces Load(IPrototypeManager prototypes, IResourceCache resources)
    {
        var result = new CMU3DSceneSurfaces();
        foreach (var _ in LoadSteps(prototypes, resources, result)) { }
        return result;
    }

    internal static IEnumerable<int> LoadSteps(IPrototypeManager prototypes, IResourceCache resources,
        CMU3DSceneSurfaces result)
    {
        // These models share texture directories with unrelated effects.
        var coverage = new HashSet<ProtoId<CMU3DSurfacePrototype>>();
        foreach (var id in new[] { "CMU3DPlanetSpiderWeb", "CMU3DPlanetCobweb1", "CMU3DPlanetCobweb2", "CMU3DPlanetRMCPlanterBox" })
        {
            if (!prototypes.TryIndex<CMU3DModelPrototype>(id, out var model))
                continue;

            coverage.UnionWith(model.CornerSurfaces);
            foreach (var part in model.Parts.Concat(model.SpriteStates.Values.SelectMany(state => state.Frames).SelectMany(frame => frame.Parts)))
            {
                if (part.Surface is { } texture)
                    coverage.Add(texture);
            }
        }

        byte[]? scratch = null;
        var pages = prototypes.EnumeratePrototypes<CMU3DSurfacePrototype>().GroupBy(s => s.AtlasIndex >> 8).ToArray();
        var completed = 0;
        foreach (var page in pages)
        {
            if (resources.TryContentFileRead($"/ThreeD/Surfaces/{page.Key}.bin", out var packed))
            {
                using (packed)
                    result.ReadPage(packed, page.Select(s => s.AtlasIndex).Order(),
                        scratch ??= new byte[MaximumImageSize * MaximumImageSize * 4]);
            }
            else
            {
                // Developer checkouts have editable PNGs, including the original RSI states.
                foreach (var surface in page)
                {
                    if (result._images.Count % 16 == 0)
                        yield return completed * 100 / pages.Length;
                    using var stream = resources.ContentFileRead(surface.Texture);
                    using var image = Image.Load<Rgba32>(stream);
                    var pixels = new Rgba32[image.Width * image.Height];
                    image.GetPixelSpan().CopyTo(pixels);
                    result.Add(surface.AtlasIndex, image.Width, image.Height, pixels);
                }
            }
            // The dimension row's blue byte selects ordered coverage for translucent model art.
            // Keep CPU picking at the original half-alpha threshold.
            foreach (var surface in page)
            {
                if (coverage.Contains(surface.ID) || PreservesModelAlpha(surface.ID))
                    result._information[surface.AtlasIndex - 1].B = 255;
            }
            yield return ++completed * 100 / pages.Length;
        }
        // Tile art already ships with the client. Share each source strip across every tile using it.
        var nextTile = 1;
        ushort AddTile(int side, Rgba32[] pixels)
        {
            if (nextTile > Maximum)
                throw new InvalidOperationException("Too many distinct floor and edge frames for the 3D tile atlas.");
            var index = (ushort) nextTile++;
            result.AddImage(TileOffset + index, side, side, pixels);
            return index;
        }

        result.EmptyFloor = AddTile(1, [new Rgba32(0, 0, 0, 0)]);
        var sources = prototypes.EnumeratePrototypes<ContentTileDefinition>()
            .Where(tile => tile.Sprite.HasValue).Select(tile => tile.Sprite!.Value)
            .Distinct().OrderBy(path => path.ToString(), StringComparer.Ordinal);
        foreach (var path in sources)
        {
            if (!resources.TryContentFileRead(path, out var tileStream))
                continue;
            using var stream = tileStream;
            using var strip = Image.Load<Rgba32>(stream);
            const int side = 32;
            if (strip.Height != side || strip.Width % side != 0)
                continue;
            var frames = new ushort[strip.Width / side];
            var source = strip.GetPixelSpan();
            for (var variant = 0; variant < frames.Length; variant++)
            {
                var pixels = new Rgba32[side * side];
                for (var row = 0; row < side; row++)
                    source.Slice(row * strip.Width + variant * side, side).CopyTo(pixels.AsSpan(row * side));
                frames[variant] = AddTile(side, pixels);
            }
            result._floorFrames.Add(path, frames);
        }
        foreach (var tile in prototypes.EnumeratePrototypes<ContentTileDefinition>())
        foreach (var (direction, path) in tile.EdgeSprites)
        {
            var turn = EdgeQuarterTurns(direction);
            if (result._edgeFrames.ContainsKey((path, turn)) || !resources.TryContentFileRead(path, out var input))
                continue;
            using var stream = input;
            using var image = Image.Load<Rgba32>(stream);
            if (image.Width != 32 || image.Height != 32)
                continue;
            var edgeSource = image.GetPixelSpan();
            var pixels = new Rgba32[1024];
            for (var y = 0; y < 32; y++)
            for (var x = 0; x < 32; x++)
            {
                var uv = FloorCoordinates(new Vector3((x + .5f) / 32 - .5f, .5f - (y + .5f) / 32, 0), (byte) turn);
                pixels[y * 32 + x] = edgeSource[(int) (uv.Y * 32) * 32 + (int) (uv.X * 32)];
            }
            var index = AddTile(32, pixels);
            result._edgeFrames.Add((path, turn), index);
        }
        // Runtime slices use the same free-slot allocator as tile edges, after
        // all existing frames. No new static model or atlas binding is required.
        if (prototypes.TryIndex<CMU3DSurfacePrototype>(CMU3DTerrainCutout.BorderSide, out var border) &&
            result._images.TryGetValue(border.AtlasIndex, out var imageData) &&
            imageData.Width == 32 && imageData.Height == 89)
        {
            // Intake faces are model parts, so use unassigned model slots.
            var nextSlot = Maximum;
            for (var i = 0; i < CMU3DTerrainCutout.IntakeRects.Length; i++)
            {
                var (x, y, width, height) = CMU3DTerrainCutout.IntakeRects[i];
                var pixels = new Rgba32[width * height];
                for (var row = 0; row < height; row++)
                    Array.Copy(imageData.Pixels, (y + row) * imageData.Width + x, pixels, row * width, width);
                while (nextSlot > 0 && result._images.ContainsKey(nextSlot))
                    nextSlot--;
                if (nextSlot == 0)
                    throw new InvalidOperationException("No model slot available for a terrain intake face.");
                var id = (ushort) nextSlot--;
                result.Add(id, width, height, pixels);
                result._intakeFaces.Add(CMU3DTerrainCutout.IntakeLabel(i), id);
            }
        }
    }

    // Pages contain up to 256 original RGBA images in ascending slot order.
    // Check the slots before use so stale assets cannot silently substitute the wrong art.
    internal void ReadPage(Stream stream, IEnumerable<ushort> slots, byte[] bytes)
    {
        using var input = new DeflateStream(stream, CompressionMode.Decompress, leaveOpen: true);
        using var reader = new BinaryReader(input);
        foreach (var index in slots)
        {
            if (reader.ReadUInt16() != index)
                throw new InvalidDataException($"Mismatched CMU3D surface slot {index}.");
            var width = reader.ReadByte() + 1;
            var height = reader.ReadByte() + 1;
            var pixels = new Rgba32[width * height];
            input.ReadExactly(bytes, 0, pixels.Length * 4);
            for (var i = 0; i < pixels.Length; i++)
            {
                var offset = i * 4;
                pixels[i] = new Rgba32(bytes[offset], bytes[offset + 1], bytes[offset + 2], bytes[offset + 3]);
            }
            Add(index, width, height, pixels);
        }
        if (input.ReadByte() != -1)
            throw new InvalidDataException("Unexpected extra CMU3D surfaces in page.");
    }

    internal (int Width, int Height, Rgba32[] Pixels) ImageData(ushort index) => _images[index];

    private static int EdgeQuarterTurns(Direction direction) => direction switch
    {
        Direction.East or Direction.NorthEast => 1,
        Direction.North or Direction.NorthWest => 2,
        Direction.West or Direction.SouthWest => 3,
        _ => 0
    };

    public ushort EdgeFrame(ResPath path, Direction direction) => _edgeFrames.GetValueOrDefault((path, EdgeQuarterTurns(direction)));

    public ushort FloorFrame(ResPath sprite, byte variant) =>
        _floorFrames.TryGetValue(sprite, out var frames) && variant < frames.Length ? frames[variant] : (ushort) 0;

    /// <summary>Express the grid's texture transform in the cardinal ramp's local coordinates.</summary>
    public static byte RampFloorRotation(byte tileFlags, Vector2i ascent)
    {
        var quarterTurns = ascent.X != 0 ? -ascent.X : ascent.Y < 0 ? 2 : 0;
        var mirrored = (tileFlags & 4) != 0;
        return (byte) ((tileFlags & 4) | ((tileFlags + (mirrored ? quarterTurns : -quarterTurns)) & 3));
    }

    public static Vector2 FloorCoordinates(Vector3 local, byte rotationMirroring)
    {
        var uv = new Vector2(local.X + .5f, .5f - local.Y);
        if (rotationMirroring >= 4)
            uv.X = 1 - uv.X;
        return (rotationMirroring % 4) switch
        {
            1 => new Vector2(1 - uv.Y, uv.X),
            2 => Vector2.One - uv,
            3 => new Vector2(uv.Y, 1 - uv.X),
            _ => uv,
        };
    }

    public Rgba32[] AtlasPixels()
    {
        var size = Size;
        var result = new Rgba32[checked(size.X * size.Y)];
        foreach (var (index, image) in _images)
        {
            var (x, y) = _origins[index];
            for (var row = 0; row < image.Height; row++)
                image.Pixels.AsSpan(row * image.Width, image.Width).CopyTo(result.AsSpan((y + row) * size.X + x, image.Width));
        }
        return result;
    }

    public static Vector2 Coordinates(Vector3 local, CMU3DSurfaceAxis axis, float verticalScale = 1)
    {
        return axis switch
        {
            CMU3DSurfaceAxis.XY => new Vector2(local.X + .5f, .5f - local.Y),
            CMU3DSurfaceAxis.YZ => new Vector2(.5f - local.Y, 1 - (local.Z + .5f) * verticalScale),
            _ => new Vector2(local.X + .5f, 1 - (local.Z + .5f) * verticalScale),
        };
    }

    public Rgba32 Sample(ushort index, Vector2 uv) => SampleImage(index, uv);

    public Rgba32 SampleTile(ushort index, Vector2 uv) => SampleImage(TileOffset + index, uv);

    private Rgba32 SampleImage(int index, Vector2 uv)
    {
        if (!_images.TryGetValue(index, out var image))
            return new Rgba32(0, 0, 0, 0);
        var x = Math.Clamp((int) MathF.Floor(uv.X * image.Width), 0, image.Width - 1);
        var y = Math.Clamp((int) MathF.Floor(uv.Y * image.Height), 0, image.Height - 1);
        return image.Pixels[y * image.Width + x];
    }

    public bool OpaqueAt(CMU3DSceneBox box, Vector3 normalizedLocal)
    {
        if (box.SurfaceAxis == CMU3DSurfaceAxis.Floor)
        {
            var floorUv = FloorCoordinates(normalizedLocal, box.TileRotationMirroring);
            // Geological shells reuse the floor projection but still carry model IDs.
            if (box.GeologicalCrownSteps != 0)
                return Sample(box.SurfaceIndex, floorUv).A >= 128;
            var opacity = SampleTile(box.SurfaceIndex, floorUv).A / 255f;
            var top = box.Shape == CMU3DPartShape.WedgeY ? normalizedLocal.Y :
                box.Shape == CMU3DPartShape.WedgeYReverse ? -normalizedLocal.Y : .5f;
            if (box.FloorEdges is { } edges && normalizedLocal.Z >= top - .0001f)
            {
                var edgeUv = FloorCoordinates(normalizedLocal, box.EdgeRotation);
                for (var pass = 0; pass <= box.ExtraEdgePasses; pass++)
                {
                    foreach (var edge in edges)
                        opacity += (1 - opacity) * SampleTile(edge, edgeUv).A / 255f;
                }
            }
            return opacity >= .5f;
        }
        var uv = Coordinates(normalizedLocal, box.SurfaceAxis, box.SurfaceVScale);
        if (box.SurfaceFlipU)
            uv.X = 1 - uv.X;
        return Sample(box.SurfaceIndex, uv).A >= 128;
    }
}
