namespace Content.Server.CMU14.Xenomorphs.Packs;

// Positive local Y faces the approach. Gates have two independent leaves.
public static class CMUResinKit
{
    public static readonly Dictionary<string,string> Pieces = new()
    {
        ["Post"] = "ENW",
        ["Pier"] = "EENWW",
        ["Shield"] = "EE",
        ["Wing"] = "EEE",
        ["Gate"] = "E",
        ["Corner"] = "EENN",
        ["Bar"] = "E",
        ["Stub"] = "",
        ["Dogleg"] = "EENNE",
        ["Hook"] = "EEN",
        ["Elbow"] = "EN",
    };

    public static readonly Dictionary<string, (string Piece, int X, int Y, int Turn)[]> Plans = new()
    {
        ["Pinwheel"] = [
            ("Post",-10,5,0), ("Post",-6,6,0), ("Post",-2,7,0),
            ("Post",2,8,0), ("Post",6,9,0), ("Post",-9,1,0),
            ("Post",-5,2,0), ("Post",-1,3,0), ("Post",3,4,0),
            ("Post",7,5,0), ("Post",-8,-3,0), ("Post",-4,-2,0),
            ("Post",0,-1,0), ("Post",4,0,0), ("Post",8,1,0),
            ("Post",-7,-7,0), ("Post",-3,-6,0), ("Post",1,-5,0),
            ("Post",5,-4,0), ("Post",9,-3,0), ("Gate",-8,6,0),
            ("Gate",-9,3,1), ("Gate",-4,7,0), ("Gate",-5,4,1),
            ("Gate",0,8,0), ("Gate",-1,5,1), ("Gate",4,9,0),
            ("Gate",3,6,1), ("Gate",7,7,1), ("Gate",-7,2,0),
            ("Gate",-8,-1,1), ("Gate",-3,3,0), ("Gate",-4,0,1),
            ("Gate",1,4,0), ("Gate",0,1,1), ("Gate",5,5,0),
            ("Gate",4,2,1), ("Gate",8,3,1), ("Gate",-6,-2,0),
            ("Gate",-7,-5,1), ("Gate",-2,-1,0), ("Gate",-3,-4,1),
            ("Gate",2,0,0), ("Gate",1,-3,1), ("Gate",6,1,0),
            ("Gate",5,-2,1), ("Gate",9,-1,1), ("Gate",-5,-6,0),
            ("Gate",-1,-5,0), ("Gate",3,-4,0), ("Gate",7,-3,0),
        ],
        ["Switchback"] = [
            ("Post",-6,6,0), ("Post",-2,7,0), ("Post",-5,2,0),
            ("Post",-1,3,0), ("Post",3,4,0), ("Post",-4,-2,0),
            ("Post",0,-1,0), ("Post",4,0,0), ("Post",1,-5,0),
            ("Post",5,-4,0), ("Gate",-4,7,0), ("Gate",-5,4,1),
            ("Gate",-1,5,1), ("Gate",-4,0,1), ("Gate",1,4,0),
            ("Gate",0,1,1), ("Gate",4,2,1), ("Gate",-2,-1,0),
            ("Gate",1,-3,1), ("Gate",5,-2,1), ("Gate",3,-4,0),
        ],
        ["Bastion"] = [
            ("Post",-2,9,0), ("Post",2,8,0), ("Post",6,7,0),
            ("Post",-7,6,0), ("Post",-3,5,0), ("Post",1,4,0),
            ("Post",5,3,0), ("Post",9,2,0), ("Post",-8,2,0),
            ("Post",-4,1,0), ("Post",4,-1,0), ("Post",8,-2,0),
            ("Post",-9,-2,0), ("Post",-5,-3,0), ("Post",-1,-4,0),
            ("Post",3,-5,0), ("Post",7,-6,0), ("Post",-10,-6,0),
            ("Post",-6,-7,0), ("Post",2,-9,0), ("Post",6,-10,0),
            ("Gate",0,9,0), ("Gate",-2,7,1), ("Gate",4,8,0),
            ("Gate",2,6,1), ("Gate",6,5,1), ("Gate",-5,6,0),
            ("Gate",-7,4,1), ("Gate",-1,5,0), ("Gate",3,4,0),
            ("Gate",7,3,0), ("Gate",5,1,1), ("Gate",9,0,1),
            ("Gate",-6,2,0), ("Gate",-8,0,1), ("Gate",-4,-1,1),
            ("Gate",6,-1,0), ("Gate",8,-4,1), ("Gate",-7,-2,0),
            ("Gate",-9,-4,1), ("Gate",-3,-3,0), ("Gate",-5,-5,1),
            ("Gate",1,-4,0), ("Gate",5,-5,0), ("Gate",3,-7,1),
            ("Gate",7,-8,1), ("Gate",-8,-6,0), ("Gate",4,-9,0),
        ],
    };
    public static Vector2i Rotate(Vector2i tile, int turn) => (turn & 3) switch
    {
        1 => new(-tile.Y,tile.X),
        2 => -tile,
        3 => new(tile.Y,-tile.X),
        _ => tile,
    };

    public static IEnumerable<Vector2i> Chain(string name, int x, int y, int turn)
    {
        var tile = new Vector2i(x,y);
        yield return tile;
        foreach (var c in Pieces[name])
        {
            if (c == ' ') continue;
            tile += Rotate(c switch
            {
                'N' => new(0,1), 'S' => new(0,-1), 'E' => new(1,0), 'W' => new(-1,0),
                _ => throw new ArgumentException("Unknown resin segment"),
            }, turn);
            yield return tile;
        }
    }
}
