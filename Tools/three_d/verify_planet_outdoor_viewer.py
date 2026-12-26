"""Render the actual offline viewer with the outdoor batch in a headless Chromium browser."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
from PIL import Image
from tempfile import TemporaryDirectory
from threading import Event, Thread

import build_models as bm
from author_planet_outdoor_appearances import ART, OUTPUT
import author_planet_environment_props as props
from planet_tile_edges import compose, data_url


def low_alpha_decals(models):
    for model in models:
        if 'ObjEffectDecal' not in model['id']:
            continue
        with Image.open(props.TEXTURES/(model['parts'][0]['surface']+'.png')) as frame:
            maximum=frame.getchannel('A').getextrema()[1]
        if 0 < maximum < 128:
            yield model,maximum


def verify(browser, wall_stain_scene=None, stain_order_scene=None, remains_scene=None, hunter_glows=None, cave_boards=None, discarded=False, smooth_carpets=None, grave_markers=None, hydro_lattice=None, gauze_scraps=None, hunter_pelts=None, towercap=False, ice_shards=False, stone_grave=None, cut_flowers=False, statues=False, fountains=False, streamers=False, landing_signs=False, bonfire=False, ground_remains=False, lv624_placed=None, gold_display=None):
    with TemporaryDirectory(ignore_cleanup_errors=True) as work:
        root = Path(work)
        www = root / "www"
        www.mkdir()
        shutil.copytree(Path(__file__).with_name("viewer"), www/"viewer")
        shutil.copy(Path(__file__).with_name("planet-scenery")/"outdoor-viewer-check.html", www/"index.html")
        # Build the normal atlas with only the surfaces used by this regression.
        art = root/"art"
        art.mkdir()
        shutil.copy(ART, art)
        shutil.copy(props.ART, art)
        if smooth_carpets:
            shutil.copy(bm.WORLD_SOURCE/"planet_smooth_carpets_art.yml",art)
        if grave_markers:
            import author_planet_grave_markers as graves
            shutil.copy(graves.ART,art)
        if hydro_lattice:
            import author_planet_hydro_lattice as lattice
            shutil.copy(lattice.ART,art)
        if stone_grave:
            import author_planet_stone_grave as grave
            shutil.copy(grave.ART, art)
            shutil.copy(grave.WOOD_ART, art)
        if ice_shards:
            import author_planet_ice_shards as ice
            shutil.copy(ice.ART, art)
        if fountains:
            import author_planet_fountains as fountain
            shutil.copy(fountain.ART,art)
        if streamers:
            import author_planet_streamers as streamer
            shutil.copy(streamer.ART,art)
        if lv624_placed:
            ground_remains = True
            shutil.copy(bm.WORLD_SOURCE/"colony_architecture_walls.yml",art)
        if ground_remains:
            import author_planet_ground_remains as debris
            shutil.copy(debris.ART,art)
            shutil.copy(bm.WORLD_SOURCE/"garrison_foam_wall_art.yml", art)
        if bonfire:
            import author_planet_bonfire as fire
            shutil.copy(fire.ART,art)
        if landing_signs:
            import author_planet_landing_signs as signs
            shutil.copy(signs.ART,art)
        produce_batches = []
        if statues:
            import author_planet_statues as statuary
            import author_planet_statue_pedestal as statue_base
            import author_planet_colossal_warriors as warriors
            import author_planet_concrete_sculpture as concrete
            import author_planet_basalt_obelisk as basalt
            shutil.copy(statuary.ART, art)
            shutil.copy(statue_base.ART, art)
            shutil.copy(statue_base.GIANT_ART, art)
            shutil.copy(warriors.ART, art)
            shutil.copy(concrete.ART, art)
            shutil.copy(basalt.ART, art)
        if cut_flowers:
            import author_planet_cut_flowers as flowers
            shutil.copy(flowers.ART, art)
            for filename in ("garrison_furniture_art.yml", "garrison_bedsheets_art.yml", "planet_vases_art.yml",
                             "colony_architecture_walls.yml","garrison_decor_final_cloud_art.yml"):
                shutil.copy(bm.WORLD_SOURCE/filename, art)
            produce_batches.append(flowers.MODELS)
        if towercap:
            import author_planet_towercap as log
            shutil.copy(log.ART, art)
            produce_batches.append(log.MODELS)
        if gauze_scraps:
            import author_planet_gauze_scraps as scraps
            shutil.copy(scraps.ART,art)
        if hunter_pelts:
            import author_planet_hunter_pelts as pelts
            shutil.copy(pelts.ART,art)
            shutil.copy(bm.WORLD_SOURCE/"colony_architecture_hunter_deck.yml",art)
        if discarded:
            import author_planet_discarded_books as books
            import author_planet_discarded_glass as glass
            import author_planet_mine_scenery as mine
            import author_planet_salvage_pots as pots
            import author_planet_salvage_bins as bins
            import author_planet_barrel_scenery as barrels
            for file in (books.ART,glass.ART,mine.ART,pots.ART,bins.ART,barrels.ART,bm.WORLD_SOURCE/"planet_chapel_carpet_art.yml",
                         bm.WORLD_SOURCE/"planet_patterned_carpets_art.yml"):
                shutil.copy(file,art)
        if cave_boards:
            import author_planet_cave_planks as boards
            import author_planet_floor_litter as litter
            paper=bm.WORLD_SOURCE/"garrison_floor_papers.yml"
            for file in (boards.ART,litter.ART,paper):
                shutil.copy(file,art)
        if hunter_glows:
            import author_planet_hunter_glows as glow_assets
            deck_models = bm.WORLD_SOURCE/"colony_architecture_hunter_deck.yml"
            shutil.copy(glow_assets.ART,art)
            shutil.copy(deck_models,art)
        import author_planet_wall_stains as stains
        if wall_stain_scene or stain_order_scene:
            shutil.copy(stains.ART, art)
        if gold_display:
            import author_planet_gold_display as gold
            shutil.copy(gold.ART, art)
        bm.surfaces.SOURCE = art
        models = bm.load_models(OUTPUT) + bm.load_models(props.OUTPUT)
        discarded_cases=[]
        if gold_display:
            from verify_planet_loose_ore import viewer_cases as gold_cases
            models.extend(bm.load_models(gold.MODELS))
            models.extend(bm.load_models(bm.WORLD_SOURCE/"planet_loose_ore.yml"))
            for file,uid in (("garrison_models.yml","CMU3DStorageRack"),("garrison_environment.yml","CMU3DSmallWallLight")):
                models.extend(bm.load_models(bm.WORLD_SOURCE/file,scene_model_ids={uid}))
            discarded_cases.extend(gold_cases(gold_display, models))
        foam_contact = None
        if ground_remains:
            from foam_wall_states import compose_parts
            from verify_planet_ground_remains import viewer_case as debris_case
            foam, = bm.load_models(bm.WORLD_SOURCE/"garrison_foam_wall.yml")
            models.append(foam)
            foam_contact = dict(modelId=foam["id"], parts=compose_parts(foam, 12))
            for model in bm.load_models(debris.MODELS):
                models.append(model)
                discarded_cases.append(debris_case(model))
            if lv624_placed:
                from verify_planet_ground_remains import lv624_viewer_case
                models.extend(bm.load_models(bm.WORLD_SOURCE/"colony_architecture_walls.yml",scene_model_ids={"CMU3DMetalStructuralWall"}))
                discarded_cases.append(lv624_viewer_case(lv624_placed,models))
        if bonfire:
            from verify_planet_bonfire import viewer_cases as fire_cases
            model, = bm.load_models(fire.MODELS)
            models.append(model)
            discarded_cases.extend(fire_cases(model))
        if landing_signs:
            from verify_planet_landing_signs import viewer_cases as sign_cases
            for model in bm.load_models(signs.MODELS):
                models.append(model)
                discarded_cases.extend(sign_cases(model))
        if streamers:
            from verify_planet_streamers import viewer_case
            for model in bm.load_models(streamer.MODELS):
                models.append(model)
                discarded_cases.append(viewer_case(model))
        if fountains:
            from verify_planet_fountains import viewer_cases as fountain_cases
            for model in bm.load_models(fountain.MODELS):
                models.append(model)
                discarded_cases.extend(fountain_cases(model))
        if stone_grave:
            models.extend(bm.load_models(grave.MODELS) + bm.load_models(grave.WOOD_MODELS))
            discarded_cases.extend(json.loads(stone_grave.read_bytes()))
        if ice_shards:
            shards = bm.load_models(ice.MODELS)
            models.extend(shards)
            for shard in shards:
                source = Image.open(bm.resource_file(ice.RSI) / (shard["referenceState"] + ".png")).convert("RGBA")
                for turn in range(4):
                    frame = source.rotate(90*turn)
                    samples = [[64+x,95-y,frame.getpixel((x,y))] for y in range(32) for x in range(32)]
                    discarded_cases.append(dict(id=shard["id"], turn=turn, samples=samples))
        if statues:
            from PIL import ImageColor
            from verify_planet_colossal_statues import viewer_cases
            colossal = bm.load_models(warriors.MODELS)
            models.extend(colossal)
            discarded_cases.extend(viewer_cases(colossal))
            for batch in (concrete,basalt):
                sculpture, = bm.load_models(batch.MODELS)
                models.append(sculpture)
                source = Image.open(bm.resource_file(sculpture["referenceRsi"])/(sculpture["referenceState"]+".png")).convert("RGBA")
                w,h = source.size
                baseline = source.getbbox()[3]
                front_pixels = set()
                for part in sculpture["parts"]:
                    if part.get("surfaceAxis")!="XZ":
                        continue
                    l = round(w/2+32*part["min"][0])
                    t = round(baseline-32*(part["min"][1]+part["max"][2]))
                    paint = bm.surfaces.load_surfaces()[part["surface"]]["image"]
                    front_pixels.update((l+x,t+y) for y in range(paint.height) for x in range(paint.width)
                                        if paint.getpixel((x,y))[3])
                samples = [[80-w//2+x,79+h//2-y,source.getpixel((x,y)),(x,y) in front_pixels] for y in range(h) for x in range(w)]
                discarded_cases.append(dict(id=sculpture["id"],oblique=True,samples=samples,entities=[
                    dict(id=1,modelId=sculpture["id"],position=[0,0,(h/2-baseline)/32])]))
            for source,seam in ((statue_base.MODELS,17),(statue_base.GIANT_MODELS,50)):
                base, = bm.load_models(source)
                models.append(base)
                with Image.open(bm.resource_file(base["referenceRsi"])/(base["referenceState"]+".png")) as original:
                    tint = ImageColor.getcolor(base["referenceTint"], "RGBA")
                    frame = original.convert("RGBA")
                    samples = [[80-frame.width//2+x,79+frame.height//2-y,
                                [(v*k+127)//255 for v,k in zip(frame.getpixel((x,y)),tint)],y>=seam]
                               for y in range(frame.height) for x in range(frame.width)]
                discarded_cases.append(dict(id=base["id"],oblique=True,samples=samples))
            for model in bm.load_models(statuary.MODELS):
                models.append(model)
                direction = model["referenceDirection"]
                left, top = direction%2*32, direction//2*32
                with Image.open(bm.resource_file(statuary.RSI) / (model["referenceState"]+".png")) as sheet:
                    frame = sheet.convert("RGBA").crop((left,top,left+32,top+32))
                samples = [[49+2*x,143-2*y,frame.getpixel((x,y))] for y in range(32) for x in range(32)]
                discarded_cases.append(dict(id=model["id"], front=True, samples=samples))
        for batch in produce_batches:
            for model in bm.load_models(batch):
                models.append(model)
                with Image.open(bm.resource_file(model["referenceRsi"]) / (model["referenceState"]+".png")) as source:
                    for turn in range(4):
                        frame = source.convert("RGBA").rotate(90*turn)
                        samples = [[64+x,95-y,frame.getpixel((x,y))] for y in range(32) for x in range(32)]
                        discarded_cases.append(dict(id=model["id"], turn=turn, samples=samples))
        if cut_flowers:
            import inventory
            from verify_planet_cut_flowers import viewer_contacts
            for filename, uid in (("garrison_models.yml","CMU3DBed"), ("garrison_bedsheets.yml","CMU3DBedsheetBrown"),
                                  ("planet_vases.yml","CMU3DPlanetRMCFlowerVase"),
                                  ("planet_vases.yml","CMU3DPlanetRMCFlowerVaseBlue"),
                                  ("planet_flower_medal.yml","CMU3DPlanetRMCMedalBronzeService"),
                                  ("planet_flower_wreath.yml","CMU3DPlanetRMCMedalBronzeServiceOnFlowers"),
                                  ("planet_flower_wreath.yml","CMU3DPlanetClothingHeadHatFlowerWreath"),
                                  ("planet_flower_wreath.yml","CMU3DPlanetClothingHeadHatFlowerWreathOnFlowers"),
                                  ("planet_flower_wreath.yml","CMU3DPlanetRMCMedalEmeraldService"),
                                  ("planet_flower_wreath.yml","CMU3DPlanetRMCMedalEmeraldServiceOnFlowers"),
                                  ("planet_flower_wreath.yml","CMU3DPlanetFoodPoppyOnMedal"),
                                  ("planet_flower_arrangements.yml","CMU3DPlanetBlueVaseOverHorizonFlower"),
                                  ("planet_flower_arrangements.yml","CMU3DPlanetMemorialFlowerEdge"),
                                  ("garrison_decor_final_cloud.yml","CMU3DCMMemorialMaintainersDecorFinalCloud"),
                                  ("garrison_environment.yml","CMU3DWallTubeLight"),
                                  ("colony_architecture_walls.yml","CMU3DSolarisStructuralWall")):
                models.extend(bm.load_models(bm.WORLD_SOURCE/filename, scene_model_ids={uid}))
            inv = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
            resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]["entity"])
            discarded_cases.extend(viewer_contacts(models, inv, resolver))
            for model in (m for m in models if m.get("referencePrototype") == "RMCMedalEmeraldService"):
                delays = model["spriteStates"]["icon"]["delays"]
                source = bm.resource_file(model["referenceRsi"])/"icon.png"
                with Image.open(source) as sheet:
                    for index in range(len(delays)+1):
                        left = 32*(index % len(delays))
                        frame = sheet.crop((left,0,left+32,32)).convert("RGBA")
                        discarded_cases.append(dict(id=model["id"], seconds=sum(delays[:index])+.001,
                            entities=[dict(id=1,modelId=model["id"],position=[0,0,0])],
                            samples=[[64+x,95-y,frame.getpixel((x,y))] for y in range(32) for x in range(32)]))
        if smooth_carpets:
            models.extend(bm.load_models(bm.WORLD_SOURCE/"planet_smooth_carpets.yml"))
        if discarded:
            from verify_planet_discarded_scenery import viewer_samples
            debris=bm.load_models(books.MODELS)+bm.load_models(glass.MODELS)+bm.load_models(mine.MODELS)
            models.extend(debris)
            discarded_cases.extend(viewer_samples(debris))
            from verify_planet_barrel_scenery import viewer_samples as barrel_samples
            arrangements=bm.load_models(barrels.MODELS)
            models.extend(arrangements)
            discarded_cases.extend(barrel_samples(arrangements))
            for container in bm.load_models(pots.MODELS)+bm.load_models(bins.MODELS):
                models.append(container)
                with Image.open(pots.SOURCE/(container["referenceState"]+".png")) as original:
                    frame=original.convert("RGBA")
                    bottom=frame.getbbox()[3]
                    samples=[[48+x,79+2*bottom-y,frame.getpixel((x//2,y//2))] for y in range(96) for x in range(64)
                             if 0<=79+2*bottom-y<160]
                    discarded_cases.append(dict(id=container["id"],front=True,samples=samples))
            carpet,=bm.load_models(bm.WORLD_SOURCE/"planet_chapel_carpet.yml")
            models.append(carpet)
            with Image.open(bm.resource_file(carpet["referenceRsi"])/"chapel.png") as original:
                for turn in range(4):
                    frame=original.convert("RGBA").rotate(90*turn)
                    samples=[[64+x,95-y,frame.getpixel((x,y))] for y in range(32) for x in range(32)]
                    discarded_cases.append(dict(id=carpet["id"],front=False,turn=turn,samples=samples))
            for section in bm.load_models(bm.WORLD_SOURCE/"planet_patterned_carpets.yml"):
                models.append(section)
                with Image.open(bm.resource_file(section["referenceRsi"])/(section["referenceState"]+".png")) as original:
                    frame=original.convert("RGBA")
                    samples=[[64+x,95-y,frame.getpixel((x,y))] for y in range(32) for x in range(32)]
                    discarded_cases.append(dict(id=section["id"],front=False,samples=samples))
        if smooth_carpets:
            discarded_cases.extend(json.loads(smooth_carpets.read_bytes()))
        if gauze_scraps:
            models.extend(bm.load_models(scraps.MODELS))
            discarded_cases.extend(json.loads(gauze_scraps.read_bytes()))
        if hunter_pelts:
            models.extend(bm.load_models(pelts.MODELS))
            cases=json.loads(hunter_pelts.read_bytes())
            deck_ids={e["modelId"] for case in cases for e in case["entities"] if e["modelId"].startswith("CMU3DHunterDeck")}
            models.extend(bm.load_models(bm.WORLD_SOURCE/"colony_architecture_hunter_deck.yml",scene_model_ids=deck_ids))
            discarded_cases.extend(cases)
        if hydro_lattice:
            models.extend(bm.load_models(lattice.MODELS))
            entity=json.loads(hydro_lattice.read_bytes())
            entity["position"]=[0,0,0]
            sheet=Image.open(bm.resource_file(lattice.RSI)/(lattice.STATE+".png")).convert("RGBA")
            for seconds,index in ((0,0),(.899,0),(.901,1),(2.199,1),(2.201,0)):
                samples=[[64+x,95-y,sheet.getpixel((x,y+32*index))] for y in range(32) for x in range(32)]
                discarded_cases.append(dict(id=lattice.PROTO,front=False,entities=[entity],seconds=seconds,samples=samples))
            # At a horizontal eye angle the lit body must still have sides.
            discarded_cases.append(dict(id=lattice.PROTO,front=True,entities=[entity],
                samples=[[80,83,[70,70,70,255]]],sideSilhouette=True))
        if grave_markers:
            models.extend(bm.load_models(graves.MODELS))
            pair=json.loads(grave_markers.read_bytes())
            center=next(e["position"] for e in pair["instances"] if e["id"]==39625)
            for entity in pair["instances"]:
                entity["position"]=[a-b for a,b in zip(entity["position"],center)]
            frames=[]
            for folder,state in (("gravestone","gravestone1"),("cross","cross1")):
                frames.append(Image.open(bm.resource_file(f"_RMC14/Structures/Furniture/{folder}.rsi/{state}.png")).convert("RGBA"))
            composed=Image.new("RGBA",(42,32))
            composed.alpha_composite(frames[0],(10,0))
            composed.alpha_composite(frames[1])
            samples=[[28+x,143-y,composed.getpixel((x//2,y//2))] for y in range(64) for x in range(84)]
            discarded_cases.append(dict(id="Bosenmori grave marker pair",entities=pair["instances"],variants=pair["variants"],front=True,samples=samples))
        (www/"discarded.json").write_text(json.dumps(discarded_cases),encoding="utf8")
        (www/"foam-contact.json").write_text(json.dumps(foam_contact),encoding="utf8")
        board_cases=[]
        if cave_boards:
            models+=bm.load_models(boards.MODELS)+bm.load_models(litter.MODELS)+bm.load_models(paper)
            scene=json.loads(cave_boards.read_bytes())
            entities={e["id"]:e for e in scene["instances"]}
            for a,b,state,wood in ((38147,38365,"papers_2","boards_drought_we-6"),(38168,38244,"foodstuff_2","boards_drought_we-1")):
                src=Image.open(litter.SOURCE/(state+".png")).convert("RGBA")
                timber=Image.open(boards.SOURCE/(wood+".png")).convert("RGBA")
                pixels=[[x,y] for y in range(32) for x in range(32) if src.getpixel((x,y+8))[3] and timber.getpixel((x,y))[3]]
                board_cases.append(dict(board=entities[a],item=entities[b],parts=scene["geometryVariants"][entities[b]["geometryKey"]],pixels=pixels))
        (www/"cave-boards.json").write_text(json.dumps(board_cases),encoding="utf8")
        glow_cases = []
        if hunter_glows:
            from verify_planet_hunter_glows import replay
            models += bm.load_models(glow_assets.MODELS) + bm.load_models(deck_models)
            replay(*hunter_glows,viewer_cases=glow_cases)
        (www/"hunter-glows.json").write_text(json.dumps(glow_cases),encoding="utf8")
        cases = []
        if wall_stain_scene or stain_order_scene:
            models += bm.load_models(stains.OUTPUT)
        if wall_stain_scene:
            scene = json.loads(wall_stain_scene.read_text(encoding="utf8"))
            for e in scene["instances"]:
                if e.get("outdoorPresentation") == "saved blood stain" and e.get("geometryKey"):
                    cases.append(dict(entity=e, fragments=scene["geometryVariants"][e["geometryKey"]]))
            assert {c["entity"]["id"] for c in cases} >= {18038,18041}
        (www/"wall-stains.json").write_text(json.dumps(cases),encoding="utf8")
        order = {}
        if stain_order_scene:
            from verify_planet_stain_order import source_frames
            scene = json.loads(stain_order_scene.read_text(encoding="utf8"))
            lower,upper,shared,different = source_frames(bm.ROOT)
            Image.alpha_composite(lower,upper).save(www/"composed-stain.png")
            layers=[e for e in scene["instances"] if e["id"] in (10873,10981)]
            assert sorted((e["stainStackRank"],e["id"]) for e in layers) == [(0,10873),(1,10981)]
            art = {e["stainComposite"]:scene["sourceDecals"][e["stainComposite"]] for e in layers}
            order = dict(layers=layers,shared=shared,different=different,art=art)
        (www/"stain-order.json").write_text(json.dumps(order),encoding="utf8")
        remains = {}
        if remains_scene:
            scene = json.loads(remains_scene.read_text(encoding="utf8"))
            layers = {e["id"]:e for e in scene["instances"] if e["id"] in (131781,131782)}
            body, stair = layers[131781],layers[131782]
            from layout import vector
            import yaml
            source = bm.WORLD_SOURCE/"colony_architecture_tinted_steps.yml"
            model = next(m for m in yaml.safe_load(source.read_text()) if m["id"] == stair["modelId"])
            bare = [dict(min=vector(p["min"]),max=vector(p["max"]),color=p["color"]) for p in model["parts"]]
            src = Image.open(bm.resource_file("CMU14/HunterShip/effects/blood.rsi/remainsxeno.png")).convert("RGBA")
            remains = dict(body=body,stair=stair,steps=bare,fragments=scene["geometryVariants"][body["geometryKey"]],
                           pixels=[(x,y) for y in range(32) for x in range(32) if src.getpixel((x,y))[3]])
        (www/"remains.json").write_text(json.dumps(remains), encoding="utf8")
        weak = {m['id']: alpha for m,alpha in low_alpha_decals(models)}
        assert len(weak)==9
        (www/'low-alpha.json').write_text(json.dumps(weak),encoding='utf8')
        shutil.copy(bm.resource_file("Decals/dirty.rsi/dirt.png"),www/"dirt.png")
        for folder,state in [('flora_grass','grassb2'),('flora_flowers','flowersbr3')]:
            shutil.copy(bm.resource_file(f"Decals/Flora/{folder}.rsi/{state}.png"),www/(state+'.png'))
        base = "/Textures/_RMC14/Tiles/planet/auto_shale/shale_1.png"
        rim = "/Textures/_RMC14/Tiles/planet/auto_sand/sand_double_edge.png"
        palette = {str(i):dict(variants=1,textureUrl=data_url(compose(bm.ROOT,
            dict(sprite=base,variant=0,rotation=0,overlays=[] if i==0 else [(rim,i-1)]))))
            for i in range(3)}
        (www/"edge-fixture.json").write_text(json.dumps(palette), encoding="utf8")
        (www/"models.json").write_text(json.dumps(models), encoding="utf8")
        for name, data in bm.surfaces.viewer_outputs().items():
            if name == "surfaces.json":
                doc = json.loads(data)
                doc["imageUrl"] = "./surface-atlas.png"
                data = json.dumps(doc).encode()
            (www/name).write_bytes(data)
        finished = Event()
        result = []
        class ViewerHandler(SimpleHTTPRequestHandler):
            def do_POST(self):
                if self.path != "/result":
                    self.send_error(404)
                    return
                result.append(self.rfile.read(int(self.headers["Content-Length"])).decode())
                self.send_response(204)
                self.end_headers()
                finished.set()
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(ViewerHandler, directory=www))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            args = [str(browser), "--headless=new", "--no-first-run", "--disable-extensions",
                    "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-background-networking",
                    f"--user-data-dir={root/'profile'}",
                    f"http://127.0.0.1:{server.server_port}/"]
            process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                assert finished.wait(90), "Outdoor WebGL regression timed out"
                assert result == ["PASS"], result
            finally:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=15)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
    print("Headless region viewer passed fog alpha/animation wrap and two camera directions, "
          "both liquid animations and corner masks, spiderling and chasm footprints, and saved flora tint/rotation.")
    if ground_remains:
        print("Shiva foam retained 20% ash transmission at all 1,136 samples, with foreground and picking controls.")
    if gold_display:
        print("The sampled ore footprints on both Hybrisa racks and Varadero matched the connected stock colors.")
    if lv624_placed:
        print("The LV624 wall, parasite and supported hatchet matched all 259 source colors in the region viewer.")
    if wall_stain_scene:
        print("Corsat wall-stain subdivisions reproduced both unsplit source frames pixel-for-pixel before projection.")
    if stain_order_scene:
        print("Fort McNeil source overlap replay passed with reversed scene submission.")
    if remains_scene:
        print("All 159 Bosenmori remains pixels matched their unobstructed source above the rotated stair.")
    if hunter_glows:
        print("Hunter glow readbacks matched the earlier, opaque-later and translucent-later deck samples.")
    if cave_boards:
        print("Solaris floor litter matched the clear source view at all 106 paper and 95 discarded-container overlaps.")
    if discarded:
        print("Books, bottles, mine scenery, chapel carpets, salvage pots, bins and alternate barrel arrangements matched the sample colors.")
    if smooth_carpets:
        print("Saved red and black carpet corner composites matched the source in the headless viewer.")
    if grave_markers:
        print("Bosenmori's grave stone and offset wooden cross matched the composed front view.")
    if hydro_lattice:
        print("Both floating lattice poses matched through the original loop, including translucent shadows and a solid side profile.")
    if ice_shards:
        print("All four ice shard states matched source color and opacity at four rotations.")
    if statues:
        print("All 13 warrior poses, both pedestal sizes and both Port Nereid sculptures matched their source texels.")
    if streamers:
        print("All 14 Bobda streamer poses matched the source texels in the oblique WebGL view.")
    if cut_flowers:
        print("All three loose flowers matched four quarter turns; the Bush flowers and rotated wreath matched stock through the emerald medal shine.")
    if gauze_scraps:
        print("The saved gauze and crumpled paper poses matched their source pixels.")
    if hunter_pelts:
        print("All 43 pelt views matched the composed source, including their intersecting hides.")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--browser", required=True, type=Path)
    args.add_argument("--wall-stain-scene", type=Path)
    args.add_argument("--stain-order-scene", type=Path)
    args.add_argument("--remains-scene", type=Path)
    args.add_argument("--hunter-glows",nargs=2,type=Path,metavar=("SCENE","GLB"))
    args.add_argument("--cave-boards",type=Path)
    args.add_argument("--discarded",action="store_true")
    args.add_argument("--smooth-carpets",type=Path)
    args.add_argument("--grave-markers",type=Path)
    args.add_argument("--hydro-lattice",type=Path)
    args.add_argument("--gauze-scraps",type=Path)
    args.add_argument("--hunter-pelts",type=Path)
    args.add_argument("--statues", action="store_true")
    args.add_argument("--lv624-placed",type=Path,metavar="PLACED_GLB")
    args.add_argument("--ground-remains",action="store_true")
    args.add_argument("--bonfire",action="store_true")
    args.add_argument("--landing-signs",action="store_true")
    args.add_argument("--streamers",action="store_true")
    args.add_argument("--fountains",action="store_true")
    args.add_argument("--cut-flowers", action="store_true")
    args.add_argument("--towercap", action="store_true")
    args.add_argument("--ice-shards", action="store_true")
    args.add_argument("--stone-grave", type=Path)
    args.add_argument("--gold-display",type=Path,metavar="CAPTURE_DIRECTORY")
    opts = args.parse_args()
    verify(opts.browser, opts.wall_stain_scene, opts.stain_order_scene, opts.remains_scene, opts.hunter_glows, opts.cave_boards, opts.discarded, opts.smooth_carpets, opts.grave_markers, opts.hydro_lattice, opts.gauze_scraps, opts.hunter_pelts, opts.towercap, opts.ice_shards, opts.stone_grave, opts.cut_flowers, opts.statues, opts.fountains, opts.streamers, opts.landing_signs, opts.bonfire, opts.ground_remains, opts.lv624_placed, opts.gold_display)
