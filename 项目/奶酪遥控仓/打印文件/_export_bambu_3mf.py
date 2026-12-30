"""Export Bambu Studio 3MF (same structure as export_bambu_project.py)."""
from __future__ import annotations

import io
import json
import os
import uuid
import zipfile
from xml.sax.saxutils import escape

import numpy as np
import trimesh
from PIL import Image, ImageDraw

STL = os.path.join(os.path.dirname(__file__), "奶酪遥控敞口壳.stl")
OUT_3MF = os.path.join(os.path.dirname(__file__), "奶酪遥控敞口壳_H2S.3mf")
TEMPLATE = r"C:\Users\NINGMEI\Desktop\Claire\项目\Holly对讲机罩\打印文件\Holly对讲机罩_H2S.3mf"
APP = "BambuStudio-02.09.01.70"
PART_NAME = "奶酪遥控敞口壳"


def uid() -> str:
    return str(uuid.uuid4())


def mesh_xml(mesh: trimesh.Trimesh, object_id: int) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">',
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>',
        " <resources>",
        f'  <object id="{object_id}" p:UUID="{uid()}" type="model">',
        "   <mesh>",
        "    <vertices>",
    ]
    for x, y, z in mesh.vertices:
        lines.append(f'     <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>')
    lines.append("    </vertices>")
    lines.append("    <triangles>")
    for a, b, c in mesh.faces:
        lines.append(f'     <triangle v1="{int(a)}" v2="{int(b)}" v3="{int(c)}"/>')
    lines.extend(["    </triangles>", "   </mesh>", "  </object>", " </resources>", "</model>", ""])
    return "\n".join(lines)


def make_thumbnails(bounds: np.ndarray) -> tuple[Image.Image, Image.Image, Image.Image]:
    img = Image.new("RGB", (512, 512), (245, 230, 160))
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 80, 480, 420), outline=(200, 160, 80), width=4)
    draw.text((60, 40), "189 x 70 bottom down", fill=(80, 60, 20))
    draw.text((60, 460), "opening upward 100.5", fill=(80, 60, 20))
    small = img.copy()
    small.thumbnail((128, 128))
    top = img.copy()
    top.thumbnail((512, 512))
    return img, small, top


def main() -> None:
    mesh = trimesh.load(STL, force="mesh")
    mesh.merge_vertices()
    # STL already has bottom on z=0 and opening upward; keep that for support-free printing
    mesh.vertices[:, 2] -= mesh.vertices[:, 2].min()
    mesh.merge_vertices()

    mesh_id = 1
    parent_id = 2
    face_count = int(len(mesh.faces))
    mesh_uuid = uid()
    parent_uuid = uid()

    object_files = {f"3D/Objects/object_{mesh_id}.model": mesh_xml(mesh, mesh_id)}
    model_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        f' <Relationship Target="/3D/Objects/object_{mesh_id}.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        "</Relationships>\n"
    )

    model = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">',
            f' <metadata name="Application">{APP}</metadata>',
            ' <metadata name="BambuStudio:3mfVersion">1</metadata>',
            ' <metadata name="CreationDate">2025-12-24</metadata>',
            f' <metadata name="Title">{escape(PART_NAME)}</metadata>',
            " <resources>",
            f'  <object id="{parent_id}" p:UUID="{parent_uuid}" type="model">',
            "   <components>",
            f'    <component p:path="/3D/Objects/object_{mesh_id}.model" objectid="{mesh_id}" p:UUID="{mesh_uuid}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>',
            "   </components>",
            "  </object>",
            " </resources>",
            f' <build p:UUID="{uid()}">',
            f'  <item objectid="{parent_id}" p:UUID="{uid()}" transform="1 0 0 0 1 0 0 0 1 75.5 125.0 0" printable="1"/>',
            " </build>",
            "</model>",
            "",
        ]
    )

    model_settings = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            "<config>",
            f'  <object id="{parent_id}">',
            f'    <metadata key="name" value="{escape(PART_NAME)}.stl"/>',
            '    <metadata key="extruder" value="1"/>',
            '    <metadata key="sparse_infill_density" value="10%"/>',
            '    <metadata key="wall_loops" value="3"/>',
            f'    <metadata face_count="{face_count}"/>',
            f'    <part id="{mesh_id}" subtype="normal_part" uuid="{uid()}">',
            f'      <metadata key="name" value="{escape(PART_NAME)}.stl"/>',
            '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>',
            f'      <metadata key="source_file" value="{escape(PART_NAME)}.stl"/>',
            '      <metadata key="source_object_id" value="0"/>',
            '      <metadata key="source_volume_id" value="0"/>',
            '      <metadata key="source_offset_x" value="0"/>',
            '      <metadata key="source_offset_y" value="0"/>',
            '      <metadata key="source_offset_z" value="0"/>',
            f'      <mesh_stat face_count="{face_count}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>',
            "    </part>",
            "  </object>",
            "  <plate>",
            '    <metadata key="plater_id" value="1"/>',
            f'    <metadata key="plater_name" value="{escape(PART_NAME)}"/>',
            '    <metadata key="locked" value="false"/>',
            '    <metadata key="filament_map_mode" value="Auto For Flush"/>',
            '    <metadata key="thumbnail_file" value="Metadata/plate_1.png"/>',
            '    <metadata key="thumbnail_no_light_file" value="Metadata/plate_no_light_1.png"/>',
            '    <metadata key="top_file" value="Metadata/top_1.png"/>',
            '    <metadata key="pick_file" value="Metadata/pick_1.png"/>',
            f'    <model_instance><metadata key="object_id" value="{parent_id}"/><metadata key="instance_id" value="0"/><metadata key="identify_id" value="66"/></model_instance>',
            "  </plate>",
            "  <assemble>",
            "  </assemble>",
            "</config>",
            "",
        ]
    )

    with zipfile.ZipFile(TEMPLATE) as tz:
        settings = json.loads(tz.read("Metadata/project_settings.config"))

    settings["printer_settings_id"] = "Bambu Lab H2S 0.4 nozzle"
    settings["printer_model"] = "Bambu Lab H2S"
    settings["print_settings_id"] = "0.16mm High Quality @BBL H2S"
    settings["filament_settings_id"] = ["Bambu PETG Basic @BBL H2S"]
    settings["default_filament_profile"] = ["Bambu PETG Basic @BBL H2S"]
    settings["print_compatible_printers"] = ["Bambu Lab H2S 0.4 nozzle"]
    settings["layer_height"] = "0.16"
    settings["initial_layer_print_height"] = "0.2"
    settings["sparse_infill_density"] = "10%"
    settings["sparse_infill_pattern"] = "grid"
    settings["wall_loops"] = "3"
    settings["brim_type"] = "outer_only_brim"
    settings["brim_width"] = "8"
    settings["enable_support"] = "0"
    settings["curr_bed_type"] = "Textured PEI Plate"
    settings["filament_ids"] = ["GFG00"]
    settings["version"] = "02.09.01.70"
    if "filament_type" in settings:
        settings["filament_type"] = ["PETG"]
    project_settings = (json.dumps(settings, ensure_ascii=False, indent=4) + "\n").encode("utf-8")

    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>
"""
    package_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
 <Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>
 <Relationship Target="/Metadata/plate_1.png" Id="rel-4" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-middle"/>
 <Relationship Target="/Metadata/plate_1_small.png" Id="rel-5" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-small"/>
</Relationships>
"""
    cut = f"""<?xml version="1.0" encoding="utf-8"?>
<objects>
 <object id="{mesh_id}">
  <cut_id id="0" check_sum="1" connectors_cnt="0"/>
 </object>
</objects>
"""
    slice_info = f"""<?xml version="1.0" encoding="UTF-8"?>
<config>
  <header>
    <header_item key="X-BBL-Client-Type" value="slicer"/>
    <header_item key="X-BBL-Client-Version" value="02.09.01.70"/>
  </header>
</config>
"""
    thumb, small, top = make_thumbnails(mesh.bounds)

    with zipfile.ZipFile(OUT_3MF, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", package_rels)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("3D/_rels/3dmodel.model.rels", model_rels)
        for path, text in object_files.items():
            z.writestr(path, text)
        z.writestr("Metadata/project_settings.config", project_settings)
        z.writestr("Metadata/model_settings.config", model_settings)
        z.writestr("Metadata/cut_information.xml", cut)
        z.writestr("Metadata/slice_info.config", slice_info)
        z.writestr(
            "Metadata/filament_sequence.json",
            json.dumps({"plate_1": {"nozzle_sequence": [], "optimal_assignment": [], "sequence": []}}),
        )
        for name, image in (
            ("Metadata/plate_1.png", thumb),
            ("Metadata/plate_no_light_1.png", thumb),
            ("Metadata/plate_1_small.png", small),
            ("Metadata/top_1.png", top),
            ("Metadata/pick_1.png", small),
        ):
            buf = io.BytesIO()
            image.save(buf, format="PNG")
            z.writestr(name, buf.getvalue())

    print("wrote", OUT_3MF, os.path.getsize(OUT_3MF), "bounds", mesh.bounds.round(1).tolist())


if __name__ == "__main__":
    main()