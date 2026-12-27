using System.Numerics;
using Robust.Client.Graphics;
using Robust.Client.UserInterface;
using Robust.Shared.Enums;
using Robust.Shared.Input;

namespace Content.Client.CMU14.Lobby;

/// <summary>Hue around the wheel, saturation along the radius, brightness on the strip below.</summary>
public sealed class CMUGunGameColorWheel : Control
{
    private const int Segments = 72;
    private const int Rings = 5;
    private readonly DrawVertexUV2DColor[] _vertices = new DrawVertexUV2DColor[Segments * Rings * 6];
    private Vector4 _hsv = Vector4.One;
    private bool _xeno;
    private bool _dragging;
    private bool _brightness;
    private float _cachedRadius;
    private float _cachedValue = -1;
    private float Radius => Math.Max(1, Math.Min(PixelWidth, PixelHeight - 28 * UIScale) / 2f - 6 * UIScale);
    private Vector2 Center => new(PixelWidth / 2f, (PixelHeight - 28 * UIScale) / 2f);
    private float MaxSaturation => _xeno ? 0.75f : 1;
    private float MinBrightness => _xeno ? 0.7f : 0;
    public event Action<Color, bool>? Changed;

    public CMUGunGameColorWheel()
    {
        MouseFilter = MouseFilterMode.Stop;
        DefaultCursorShape = CursorShape.Hand;
    }

    public void SetColor(Color color, bool xeno)
    {
        if (_xeno != xeno)
            _cachedValue = -1;
        _xeno = xeno;
        _hsv = Color.ToHsv(color);
    }

    protected override void KeyBindDown(GUIBoundKeyEventArgs args)
    {
        base.KeyBindDown(args);
        if (args.Function != EngineKeyFunctions.UIClick)
            return;
        _brightness = args.RelativePixelPosition.Y >= PixelHeight - 26 * UIScale;
        if (!_brightness && Vector2.Distance(args.RelativePixelPosition, Center) > Radius + 5 * UIScale)
            return;
        _dragging = true;
        Pick(args.RelativePixelPosition, false);
        args.Handle();
    }

    protected override void MouseMove(GUIMouseMoveEventArgs args)
    {
        base.MouseMove(args);
        if (_dragging)
            Pick(args.RelativePixelPosition, false);
    }

    protected override void KeyBindUp(GUIBoundKeyEventArgs args)
    {
        base.KeyBindUp(args);
        if (!_dragging || args.Function != EngineKeyFunctions.UIClick)
            return;
        _dragging = false;
        Pick(args.RelativePixelPosition, true);
        args.Handle();
    }

    internal void Pick(Vector2 pixel, bool commit)
    {
        var delta = (pixel - Center) / Radius;
        if (_brightness)
            _hsv.Z = MinBrightness + (1 - MinBrightness) * Math.Clamp((delta.X + 1) / 2, 0, 1);
        else
        {
            _hsv.X = (MathF.Atan2(delta.Y, delta.X) / MathF.Tau + 1) % 1;
            _hsv.Y = Math.Min(1, delta.Length()) * MaxSaturation;
        }
        Changed?.Invoke(Color.FromHsv(_hsv), commit);
    }

    private static Vector2 Unit(float hue) => new(MathF.Cos(hue * MathF.Tau), MathF.Sin(hue * MathF.Tau));

    protected override void Draw(DrawingHandleScreen handle)
    {
        var center = Center;
        var radius = Radius;
        if (_cachedRadius != radius || _cachedValue != _hsv.Z || _vertices[0].Position != center)
        {
            _cachedRadius = radius;
            _cachedValue = _hsv.Z;
            var count = 0;
            for (var ring = 0; ring < Rings; ring++)
            for (var step = 0; step < Segments; step++)
            {
                var a = Vertex(step, ring);
                var b = Vertex(step + 1, ring);
                var c = Vertex(step, ring + 1);
                var d = Vertex(step + 1, ring + 1);
                _vertices[count++] = a;
                _vertices[count++] = c;
                _vertices[count++] = d;
                _vertices[count++] = a;
                _vertices[count++] = d;
                _vertices[count++] = b;
            }

            DrawVertexUV2DColor Vertex(int step, int ring)
            {
                var hue = (float) step / Segments;
                var fraction = (float) ring / Rings;
                var rgb = Color.FromHsv(new Vector4(hue, fraction * MaxSaturation, _hsv.Z, 1));
                return new DrawVertexUV2DColor(center + Unit(hue) * radius * fraction, Vector2.Zero, Color.FromSrgb(rgb));
            }
        }

        handle.DrawPrimitives(DrawPrimitiveTopology.TriangleList, Texture.White, _vertices);
        var marker = center + Unit(_hsv.X) * radius * (_hsv.Y / MaxSaturation);
        handle.DrawCircle(marker, 5 * UIScale, Color.Black, false);
        handle.DrawCircle(marker, 4 * UIScale, Color.White, false);

        var left = center.X - radius;
        var top = PixelHeight - 21 * UIScale;
        var bottom = PixelHeight - 5 * UIScale;
        for (var i = 0; i < 64; i++)
        {
            var hsv = _hsv;
            hsv.Z = MinBrightness + (1 - MinBrightness) * i / 63;
            handle.DrawRect(new UIBox2(left + radius * i / 32, top, left + radius * (i + 1) / 32, bottom),
                Color.FromHsv(hsv));
        }

        var x = left + 2 * radius * (_hsv.Z - MinBrightness) / (1 - MinBrightness);
        handle.DrawRect(new UIBox2(x - 3, top - 2, x + 3, bottom + 2), Color.Black);
        handle.DrawRect(new UIBox2(x - 1, top - 1, x + 1, bottom + 1), Color.White);
    }
}
