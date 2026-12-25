#!/usr/bin/env python3
"""Complete English localization tables and read-path translators for Greystone Manor V5."""
from __future__ import annotations

import re
from typing import Any

ACTORS_META_EN: dict[str, dict[str, str]] = {
    "victor": {
        "name": "Victor Thorne",
        "role": "Private Physician / Medical Trust Trustee",
        "badge": "Claims 22:30 time of death",
    },
    "clara": {
        "name": "Clara Bell",
        "role": "Confidential Secretary",
        "badge": "Brought papers upstairs at 21:40",
    },
    "oliver": {
        "name": "Oliver Hart",
        "role": "Head Chef & Cellar Steward",
        "badge": "Keeps evening tea & cellar",
    },
    "evelyn": {
        "name": "Evelyn Greystone",
        "role": "Stepdaughter / Salem Gallery Owner",
        "badge": "Aloof, guarded stepdaughter",
    },
    "grace": {
        "name": "Grace Moreau",
        "role": "Senior Housekeeper",
        "badge": "Holds the manor master keys",
    },
    "marcus": {
        "name": "Marcus Vance",
        "role": "Family Legal Counsel",
        "badge": "Senior Salem Port solicitor",
    },
}

TRUST_BAND_EN: dict[str, str] = {
    "公信稳固": "Standing Firm",
    "暗生猜忌": "Quiet Suspicion",
    "岌岌可危": "On the Brink",
}

ACTOR_MOOD_EN: dict[str, str] = {
    "已伏法认罪": "Confessed",
    "顶罪崩盘": "Fall-Guy Shattered",
    "冷笑顶罪中": "Claiming Full Blame",
    "二楼偏室看押中": "Held Upstairs",
    "已放下总匙": "Keys Laid Down",
    "静待裁决": "Awaiting Verdict",
    "波澜不惊": "Eerily Calm",
    "惊骇吐实": "Shaken Witness",
    "惊觉暗扣真相": "Catch Realized",
    "神色镇定": "Composed",
    "已由巴顿收押": "In Barton's Custody",
    "已签保密笔录": "Sealed Testimony",
    "神态从容": "Unruffled",
    "气定神闲": "Self-Assured",
    "词锋骤利": "Razor-Sharp",
    "强作镇定": "Strained Poise",
    "防线崩塌": "Defense Shattered",
    "神色慌乱": "Flustered",
    "已如实画押": "Sworn & Signed",
    "局促不安": "Uneasy",
    "神色躲闪": "Evasive",
    "已肯作证": "Ready to Testify",
    "神色骤冷": "Gone Cold",
    "冷傲戒备": "Guarded",
    "愿私下协助": "Willing to Help",
    "神情紧张": "Tense",
    "冷眼观望": "Watchful",
    "略显松动": "Softening",
    "全力协助": "Full Ally",
    "沉默寡言": "Taciturn",
    "神色莫测": "Unreadable",
}

ROOMS_EN: dict[str, dict[str, str]] = {
    "study": {
        "name": "Second-Floor Walnut Study & Dispensary Vent",
        "description": "Blizzard gusts lash the leaded panes while armed Deputy Barton guards the landing outside. Arthur lies dead across the walnut desk beside an overturned bone-china teacup; the German grandfather clock stands stopped at 22:30.",
        "atmosphere_pre_tea": "Blizzard gusts lash the leaded panes while Deputy Barton's steady boots pace the landing outside; the green banker's lamp casts a cold pool across the desk.",
        "atmosphere": "Blizzard gusts lash the leaded panes while Deputy Barton's steady boots pace the landing outside; a faint, chilled scent of bitter almonds lingers in the room.",
    },
    "parlor": {
        "name": "Ground-Floor Fireplace Parlor & Cloakroom",
        "description": "Pine logs crackle in the stone fireplace beside the bridge table and brandy decanter; in the adjoining cloakroom rests Evelyn's walnut paint trunk from Salem Gallery.",
        "atmosphere": "Pine logs crackle in the stone hearth while heavy snow seals the arched suspension bridge outside.",
    },
    "wine_cellar": {
        "name": "Underground Wine Cellar & Laundry Alcove",
        "description": "Damp stone steps lead down past Bordeaux oak crates and an iron heating return shaft rising straight to the study; in the laundry alcove hangs brass miner tag #13 draped in black mourning cloth.",
        "atmosphere": "The stone walls sweat winter chill; distant footsteps echo faintly down the heating shaft, far from the deputy's watch upstairs.",
    },
    "conservatory_archive": {
        "name": "Glass Conservatory & Old Archive Wing",
        "description": "Heavy snow bows the iron glass dome above a brass recording barograph stopped at 00:15 on Christmas Eve, a cast-iron stove, and the wrought-iron archive safe.",
        "atmosphere": "Snow-laden glass diffuses a pale glare across the conservatory, while a faint odor of scorched paper and sealing wax drifts near the cast-iron stove.",
    },
}

CLAIM_KIND_KEY: dict[str, str] = {
    "口供": "testimony",
    "物证": "evidence",
    "证词": "witness",
    "卷宗": "record",
    "异常": "anomaly",
    "铁证": "proof",
}

CLEAN_CLAIM_DISPLAY_EN: dict[str, dict[str, str]] = {
    "C_VICTOR_2230": {
        "title": "Thorne's Claim: 22:30 Heart Failure",
        "kind": "Testimony",
        "source": "Thorne's Public Statement",
        "time_window": "22:30",
        "text": "Pointing to the shattered German grandfather clock stopped at 22:30, Dr. Thorne declared Arthur died forty minutes earlier of sudden heart failure while Thorne was downstairs playing bridge.",
    },
    "C_MARCUS_DENIES_MOTIVE": {
        "title": "Marcus's Claim: Never Entered the Study",
        "kind": "Testimony",
        "source": "Marcus's Public Statement",
        "time_window": "Murder Night",
        "text": "Marcus insists he never set foot in the upstairs study that night and holds no private stake in Arthur's death or the five-year-old mine disaster.",
    },
    "C_CLOCK_SMASH": {
        "title": "Clock Glass Smashed Head-On & Hands Forced",
        "kind": "Evidence",
        "source": "Study Clock Inspection",
        "time_window": "21:46",
        "text": "The thick curved dial glass bears an inward circular blow matching a small brass hammer, fine splinters spray outward, and bright scrape marks score the brass spindle—22:30 was forced forward and smashed shut.",
    },
    "C_TEA_DRY_RIM_KCN": {
        "title": "Stone-Cold Tea & Bitter-Almond Powder on Dry Rim",
        "kind": "Evidence",
        "source": "Overturned Teacup Inspection",
        "time_window": "Murder Night",
        "text": "The spilled tea on the walnut desk is stone-cold and crusted; yet perched high on the dry inner rim of the emptied cup clings a pinch of undissolved white powder carrying a sharp bitter-almond odor.",
    },
    "C_VIAL_ODORLESS_ACONITE": {
        "title": "Dark Amber Vial in Vent (Odorless Aconite)",
        "kind": "Evidence",
        "source": "Dispensary Vent Inspection",
        "time_window": "21:49",
        "text": "A dark amber vial hidden deep inside the dispensary louver holds fiercely bitter residue with zero almond scent—concentrated, odorless medical aconite tincture.",
    },
    "C_BRIDGE_2155_2305": {
        "title": "21:55–23:05 Parlor Bridge Score Sheet",
        "kind": "Evidence",
        "source": "Bridge Table Transcription",
        "time_window": "21:55–23:05",
        "text": "The charcoal score sheet records Thorne, Evelyn, and Clara playing continuously in the ground-floor parlor from the 21:55 cut until the 23:05 break.",
    },
    "C_EVELYN_TRUNK_STOLEN": {
        "title": "Pried Paint Trunk & Missing Cyanide",
        "kind": "Evidence",
        "source": "Cloakroom Trunk Inspection",
        "time_window": "Pre-Murder",
        "text": "Fresh fine-wire pry marks score the brass clasp of Evelyn's Salem Gallery trunk, and a pinch of white crystals is missing from the fully labeled silver-plate potassium cyanide bottle.",
    },
    "C_FIREPLACE_KCN_LABEL_A_PRIME": {
        "title": "Scorched Bottle Label Scrap & Cashmere Fiber",
        "kind": "Evidence",
        "source": "Hearth Ash & Trunk Inspection",
        "time_window": "Murder Night",
        "text": "The cyanide bottle's label was hastily scraped bare, but half a charred gilt Salem Gallery label lies in the hearth ash, and a dark cashmere coat fiber dusted with silver salt snags on the pried clasp.",
    },
    "C_CELLAR_ACOUSTIC_VENT": {
        "title": "Cellar Heating Shaft Direct to Study",
        "kind": "Evidence",
        "source": "Wine Cellar Inspection",
        "time_window": "21:45",
        "text": "The riveted iron return shaft runs straight up to the second-floor study, carrying sounds clearly; fresh crate drag marks and red wine drops stain the floor beside the Bordeaux rack.",
    },
    "C_MINER_LAMP_13": {
        "title": "Miner Tag #13 Dying Inscription",
        "kind": "Evidence",
        "source": "Laundry Alcove Inspection",
        "time_window": "5 Years Ago",
        "text": "Scratched with a nail on the back of the brass lamp tag are foreman Thomas's dying words: 'Seepage note held back · Air pocket alive · Doctor came down.'",
    },
    "C_CELLAR_FOOTPRINT_0315": {
        "title": "03:15 Wet Snow Oxford Prints & Stove Ash",
        "kind": "Evidence",
        "source": "Cellar Steps Snow Inspection",
        "time_window": "03:15 AM",
        "text": "Melting snow prints leading between the cellar rear door and the glass conservatory belong to gentleman's Oxford shoes, their heels smudged with conservatory stove ash.",
    },
    "C_BAROGRAPH_TAMPER": {
        "title": "Christmas Eve Barograph Forced Backwards",
        "kind": "Evidence",
        "source": "Conservatory Barograph Inspection",
        "time_window": "Dec 24 00:15",
        "text": "The brass barograph frozen at 00:15 on Christmas Eve shows bright copper-wire scrape marks forced against its gears—matching the exact clock-tampering technique used in the study.",
    },
    "C_BAROGRAPH_TAMPER_PRE_CLOCK": {
        "text": "The brass barograph frozen at 00:15 on Christmas Eve shows bright copper-wire scrape marks forced against its gears, proving someone deliberately tampered with precision timekeeping instruments.",
    },
    "C_MARCUS_NEGATIVE_A": {
        "title": "Archive Safe M.V.-19 Film Canister",
        "kind": "Evidence",
        "source": "Old Archive Cabinet Inspection",
        "time_window": "Pre-Murder",
        "text": "Tucked in a dark corner of the iron safe sits a folding silver-halide film canister engraved 'M.V.-19', sealed with dark crimson study wax crumbs and a torn corner of a syndicate promissory stub.",
    },
    "C_MARCUS_ASH_A_PRIME": {
        "title": "Charred M.V.-19 Brass Lid & Film Scraps in Stove",
        "kind": "Evidence",
        "source": "Conservatory Stove Ash Inspection",
        "time_window": "03:15 AM",
        "text": "Among the conservatory stove ashes lie unburned sprocket scraps of silver-halide film, a fresh bead of study crimson wax, and half a charred brass lid engraved 'M.V.-19'.",
    },
    "C_CLARA_2140_BITTER": {
        "title": "Clara: Only Bitter Tea at 21:40, No Almonds",
        "kind": "Witness",
        "source": "Clara Interview",
        "time_window": "21:40",
        "text": "Clara confirms that when delivering customs papers at 21:40, she heard Arthur complain only that Thorne's hot tea was 'throat-searingly bitter'—with no bitter-almond smell in the hall.",
    },
    "C_OLIVER_HAMMER": {
        "title": "Oliver: Thorne Borrowed Brass Hammer at 21:30",
        "kind": "Witness",
        "source": "Oliver Interview",
        "time_window": "21:30",
        "text": "Oliver confirms Thorne came to the kitchen at 21:30 to carry up the hot evening tea himself and casually borrowed the small brass walnut hammer beside the hearth.",
    },
    "C_OLIVER_2145_THUD": {
        "title": "Oliver: Heard Collapse & Shattering Cup at 21:45",
        "kind": "Witness",
        "source": "Oliver's Signed Statement",
        "time_window": "21:45",
        "text": "Oliver swears that at 21:45 he heard a heavy collapse and shattering porcelain through the cellar shaft, and at 22:10 he was bringing Lyndon hot water in the west parlor.",
    },
    "C_OLIVER_TAVERN_BRIBE": {
        "title": "Oliver: £2,000 Syndicate Note at Old Oak Tavern",
        "kind": "Witness",
        "source": "Oliver's Tip",
        "time_window": "Last Month",
        "text": "Last month at the Old Oak Tavern in Greystone, Oliver glimpsed through a wooden screen as Marcus pocketed a £2,000 bearer note from the Northern Mining Syndicate.",
    },
    "C_EVELYN_CUFF_GLASS": {
        "title": "Evelyn: Glass Dust on Thorne's Cuff at 21:55, No Almond Scent",
        "kind": "Witness",
        "source": "Evelyn's Testimony",
        "time_window": "21:55",
        "text": "After clearing her timing misjudgment of Clara, Evelyn testifies she saw curved thick-glass dust clinging to Thorne's right cuff at the 21:55 cut, yet no almond odor whatsoever.",
    },
    "C_MARCUS_2146_SHATTER": {
        "title": "Marcus: Heard Study Glass Smash at 21:46",
        "kind": "Witness",
        "source": "Marcus's Signed Statement",
        "time_window": "21:46",
        "text": "Marcus signed a statement that at 21:46, on the upstairs landing, he heard thick glass smashed head-on inside the study followed by the spring lock clicking shut.",
    },
    "C_MARCUS_SEAL_HOLE": {
        "title": "Redacted Folio Gap: 22:00–22:10 Window",
        "kind": "Record",
        "source": "Notary Folio Audit",
        "time_window": "22:00–22:10",
        "text": "Reviewing last night's black censor bar for Marcus reveals a chilling fact: the concealed passage falls squarely inside the 22:00–22:10 gap when the hall stood empty.",
    },
    "C_UNSEALED_MARCUS_2200_2210": {
        "title": "Barton's Revocation Order: 22:00–22:10 Gap Closed",
        "kind": "Record",
        "source": "Judicial Revocation Warrant",
        "time_window": "22:00–22:10",
        "text": "The unredacted shell reads 'Between 22:00 and 22:10 I was in [REDACTED], while the bridge game was in full swing and the hallway stood empty.' Paired with independent proof, Barton revokes Marcus's notary privilege.",
    },
    "C_OLIVER_NIGHT_AMNESIA": {
        "title": "Dawn Anomaly: Oliver Suddenly Feigns Amnesia",
        "kind": "Anomaly",
        "source": "Dawn Interview",
        "time_window": "Day 2 Dawn",
        "text": "Oliver, cooperative last night, now averts his eyes and insists he drank too much to recall any tavern promissory note—clearly hushed during the night.",
    },
    "C_OLIVER_NIGHT_BRIBE_CRACKED": {
        "title": "Oliver Confesses: Bribed by Marcus at 03:15",
        "kind": "Witness",
        "source": "Oliver's Confession",
        "time_window": "03:15 AM",
        "text": "Confronted with hard proof, Oliver breaks down: at 03:15 Marcus coerced him with £300 and his gambling debts to feign amnesia, and Oliver saw him toss a film canister into the conservatory stove.",
    },
    "C_VICTOR_FALLGUY_CONFESSION": {
        "title": "Thorne's Suspect Confession: Claims Both Poisons",
        "kind": "Testimony",
        "source": "03:15 Detention Statement",
        "time_window": "Day 2 03:15",
        "text": "Instead of protesting in custody, Thorne coolly signs a full confession claiming the tea, the clock, AND the bitter-almond cyanide—urging Barton to seal the case immediately, contradicting his strict odorless-aconite habit.",
    },
    "C_VICTOR_0315_ACONITE_ROAR": {
        "title": "Thorne Retracts Fall-Guy Plea: Odorless Aconite Only",
        "kind": "Testimony",
        "source": "Detention Retraction",
        "time_window": "Detention",
        "text": "Learning Evelyn never left the bridge table and her trunk was rifled, Thorne turns pale and retracts his cover-up plea: he thought Evelyn finished Arthur for Helena—he swears he used only odorless aconite and someone else struck after ten!",
    },
    "C_GRACE_HELENA_ACONITE": {
        "title": "Grace: Helena's Aconite Bowl & 21:49 Hidden Vial",
        "kind": "Witness",
        "source": "Grace Interview",
        "time_window": "5 Yrs Ago & 21:49",
        "text": "Grace confirms that five years ago on the night Lady Helena died, Thorne ordered her to dump odorless aconite dregs—and at 21:49 tonight she saw a white coat stuff a vial into the dispensary vent.",
    },
    "C_GRACE_2215_AHEAD": {
        "title": "Grace: Found Arthur Cold & Clock Ahead at 22:15",
        "kind": "Witness",
        "source": "Grace's Study Entry",
        "time_window": "22:15",
        "text": "Grace testifies that when she slipped into the study with her master key at 22:15 for old ledgers, Arthur was already cold, the spilled tea smelled of bitter almonds, and the broken clock already read 22:30.",
    },
    "C_MARCUS_L1_FRAME_EVELYN": {
        "title": "Marcus's Counter-Claim: Saw Evelyn at 22:03",
        "kind": "Testimony",
        "source": "Marcus Cross-Examination",
        "time_window": "22:03 (Disputed)",
        "text": "Cornered, Marcus claims he saw Evelyn hurrying down the stairs at 22:03 lifting her hem, insisting the silver-plate potassium cyanide belonged to her gallery.",
    },
    "C_MARCUS_L1_SHATTERED": {
        "title": "Frame-Up Shattered: Bridge Sheet Clears Evelyn",
        "kind": "Record",
        "source": "Public Refutation",
        "time_window": "21:55–23:05",
        "text": "The bridge score sheet anchors Evelyn in the parlor from 21:55 to 23:05, demolishing Marcus's claim of seeing her on the stairs at 22:03.",
    },
    "C_BACKDATED_AUTOPSY_CONSPIRACY": {
        "title": "Black Pine Conspiracy: Backdated Autopsies & Trinity File",
        "kind": "Proof",
        "source": "Mine Ledger Audit",
        "time_window": "5 Years Ago",
        "text": "Five years ago Arthur ordered the shaft sealed for insurance fraud, Thorne silenced Thomas with morphine and backdated thirteen autopsies, and Marcus packaged them in the Trinity Bank claim that trapped Mentor Ward.",
    },
    "C_MARCUS_2208_STILL_ALIVE": {
        "title": "Marcus's Desperate Plea: Arthur Alive at 22:08, No Almonds",
        "kind": "Testimony",
        "source": "Marcus's Custody Confession",
        "time_window": "22:02–22:08",
        "text": "Broken in custody, Marcus admits stealing the new will addendum at 22:02 and burning the film canister—yet swears he never committed murder: at 22:08 Arthur was still breathing faintly with zero almond odor in the study!",
    },
    "C_OLIVER_2215_GRACE_STAIRS": {
        "title": "Oliver's Stairs Sighting: Marcus Down 22:08, Grace Up 22:15",
        "kind": "Witness",
        "source": "Oliver's Recall",
        "time_window": "22:08 & 22:15",
        "text": "Shaken by Marcus's 22:08 confession, Oliver recalls seeing Marcus hurry downstairs at 22:08—and after bringing Lyndon hot water at 22:10, seeing Housekeeper Grace carry her kerosene lamp quietly upstairs at 22:15!",
    },
    "C_LAMP_CYANIDE_MICROTRACE": {
        "title": "Miner Tag #13 Deep Exam: Cyanide Crystals & Walnut Nick",
        "kind": "Evidence",
        "source": "Tag #13 Re-Examination",
        "time_window": "22:15 Trace",
        "text": "Deep inside the clasp groove of brass Miner Tag #13 cling undissolved silver-plate cyanide micro-crystals with a faint almond whiff, plus a fresh dark-walnut desk nick along its lower rim—proving it entered the study at 22:15.",
    },
    "C_GRACE_TRUNK_ACCESS": {
        "title": "Trunk Catch Audit: Only Grace Knew the Hidden Inner Clasp",
        "kind": "Proof",
        "source": "Trunk & Evelyn Audit",
        "time_window": "19:30",
        "text": "The outer wire scratches were theater—the hidden inner velvet spring catch holding the cyanide bottle is unmarred. Apart from Evelyn, only Housekeeper Grace, who tended the cloakroom daily, knew how to release it cleanly.",
    },
    "C_GRACE_2215_EXECUTION": {
        "title": "Grace's Calm Admission: 22:15 Execution with Miner Tag #13",
        "kind": "Testimony",
        "source": "Grace's Confession",
        "time_window": "22:15",
        "text": "Laying down the manor master keys, Grace admits finding Arthur still breathing at 22:15, holding up brother Thomas's Miner Tag #13 before his eyes, and administering the cyanide finish to bring down all three culprits of five years ago.",
    },
}

REDACTION_DRAFTS_EN: dict[str, dict[str, Any]] = {
    "oliver": {
        "actor": "oliver",
        "intro": "Oliver asks the Notary to black out his private misdeed while preserving his formal testimony for signature.",
        "segments": [
            {"id": "o0", "text": "Tonight in the underground wine cellar, while I was ", "is_secret": False},
            {"id": "o1", "text": "secretly hauling away cases of Bordeaux to pay off gambling debts in Greystone", "is_secret": True},
            {"id": "o2", "text": ", I heard right through the iron heating shaft connected to the upstairs study ", "is_secret": False},
            {"id": "o3", "text": "a heavy collapse and a china cup shattering; I checked my pocket watch and it read 21:45.", "is_secret": False},
        ],
    },
    "marcus": {
        "actor": "marcus",
        "intro": "Marcus asks the Notary to black out his private client errand in the archive wing in exchange for signing his upstairs statement.",
        "segments": [
            {"id": "m0", "text": "At 21:46 on the night of the murder, standing at the upstairs landing, I clearly heard heavy glass smashed head-on inside the study followed by the spring latch clicking shut. ", "is_secret": False},
            {"id": "m1", "text": "Between 22:00 and 22:10 I was in ", "is_secret": False},
            {"id": "m2", "text": "the archive wing secretly retrieving escrow film negatives and a wax seal for a Salem Port client", "is_secret": True},
            {"id": "m3", "text": ", while the bridge game downstairs was in full swing and the upstairs corridor stood empty.", "is_secret": False},
        ],
    },
    "evelyn": {
        "actor": "evelyn",
        "intro": "To protect her gallery from Thorne's financial leverage, Evelyn may ask the Notary to seal her private bill in return for her 21:55 testimony.",
        "segments": [
            {"id": "e0", "text": "At 21:55, when we cut the deck for bridge, I plainly saw curved slivers of thick glass on Thorne's right cuff and smelled not a trace of bitter almonds on him. ", "is_secret": False},
            {"id": "e1", "text": "I held back until now only because Thorne holds my ", "is_secret": False},
            {"id": "e2", "text": "£5,000 forged mural promissory bill for Salem Gallery", "is_secret": True},
            {"id": "e3", "text": ", and I ask the Notary to black out this private financial matter under seal.", "is_secret": False},
        ],
    },
}

FORENSICS_EN: dict[str, dict[str, Any]] = {
    "cu_clock": {
        "title": "German Grandfather Clock",
        "zones": {
            "glass_face": "Shattered Dial Glass & Brass Spindle",
            "z_clock_keyhole": "Lower-Left Brass Winding Keyhole",
            "z_clock_frame": "Carved Mahogany Clock Case",
        },
        "methods": {
            "side_light_check": {
                "label": "Angle the desk lamp sideways across the fracture and brass spindle",
                "title": "Evidence Logged · Clock Glass Smashed Head-On & Hands Forced",
                "observation": "The thick curved glass shows an inward circular blunt impact matching a small brass hammer, fine splinters sprayed outward, and bright scrapes score the brass spindle—22:30 was forced forward and smashed shut.",
            },
            "wipe_dust_check": {
                "label": "Wipe the wooden bezel lightly with a cotton cloth for dust prints",
                "title": "Routine Check · Fresh Turpentine Wax",
                "observation": "The mahogany bezel was recently waxed with turpentine; only ordinary household dust comes off, revealing nothing about the stoppage.",
            },
            "force_turn_hands": {
                "label": "Force the jammed brass hands to test the internal movement",
                "title": "Reckless Interference (-14% Trust)",
                "observation": "Forcing the jammed hands bends the setting off-mark; Deputy Barton frowns and notes scene tampering in his log (-14% Trust).",
            },
            "m_glare_front": {
                "label": "Shine the green desk lamp straight onto the cracked glass front",
                "title": "Harsh Glare · Depth Obscured",
                "observation": "Direct frontal light bounces off the curved glass in blinding white glare, hiding both the fracture depth and the spindle scratches. Try a different lighting angle.",
            },
            "m_key_probe": {
                "label": "Insert your notary case key into the winding hole and turn half a notch",
                "title": "Triggered the Chime Hammer (-5% Trust)",
                "observation": "CLANG—a misaligned tooth trips a deep resonant strike! Deputy Barton's boots halt abruptly outside the door. Never force an unmatched key into precision clockwork.",
            },
            "m_listen_spring": {
                "label": "Lean close without touching the mechanism and listen for spring tension",
                "title": "Supporting Note: Stopped Under Full Tension (+1% Trust)",
                "observation": "The mainspring still hums taut with zero spent swing—this clock never wound down naturally. The decisive physical flaw lies at the center of the dial.",
            },
            "m_smell_oil": {
                "label": "Sniff near the keyhole for overheated or scorched gear oil",
                "title": "Routine Check: Clean Whale-Oil Lubrication",
                "observation": "The movement is meticulously oiled with neither rust nor scorching—the halt came purely from external force.",
            },
            "m_shake_clock": {
                "label": "Rock the mahogany case gently with both hands to test stability",
                "title": "Too Much Noise · Nearly Dislodged the Finial (-4% Trust)",
                "observation": "Two hundred pounds of solid mahogany groan loudly, drawing sharp glances from the doorway—anchored like stone, no falling man could ever have knocked it askew.",
            },
            "m_frame_touch": {
                "label": "Inspect the raised wood carvings for body-impact dents",
                "title": "Eliminated: Unmarred Mahogany Carvings",
                "observation": "Not a single fresh dent or fabric thread marks the projecting woodwork, ruling out a collapse against the cabinet. Move the magnifier back to the center of the dial.",
            },
            "m_secret_panel": {
                "label": "Tap the wooden back panel for a hidden compartment",
                "title": "No Hidden Catch: Solid Mahogany Backboard",
                "observation": "Only a dull, solid thud and old wrought nails—no penny-dreadful trick panel here, only hard physical traces right in front of you.",
            },
        },
    },
    "cu_teacup": {
        "title": "Overturned Bone-China Teacup",
        "zones": {
            "spilled_tea": "Tilted Cup Rim · Spilled Tea & Dry White Powder",
            "z_cup_tray": "Engraved Silver Tea Tray",
            "z_cup_pen": "Uncapped Black-and-Gold Fountain Pen",
        },
        "methods": {
            "back_of_hand_waft": {
                "label": "Test the spilled tea's warmth with your knuckles and waft the dry rim powder from half a foot away",
                "title": "Evidence Logged · Stone-Cold Tea & Bitter-Almond Powder on Dry Rim",
                "observation": "The spilled tea is stone-cold—impossible in a heated study if overturned at 22:30. Stranger still, high on the dry inner rim of the emptied cup clings undissolved white powder; wafting gently carries a sharp bitter-almond scent beneath the herbs.",
            },
            "silver_spoon_dip": {
                "label": "Dip a silver spoon into the cold tea to see if it tarnishes",
                "title": "Routine Check · Silver Unchanged",
                "observation": "The silver emerges spotless—ruling out sulfur-tainted arsenic—costing a slot with no breakthrough.",
            },
            "taste_with_tongue": {
                "label": "Dab the rim powder with a fingertip and touch it to your tongue",
                "title": "Reckless Hazard (-18% Trust)",
                "observation": "A violent bitter-almond sting nearly drops you on the spot; Deputy Barton rushes in, grabs your wrist, and issues a stern warning (-18% Trust).",
            },
            "m_check_kiln": {
                "label": "Right the overturned cup to read the porcelain kiln stamp beneath",
                "title": "Altered Scene State · Ordinary Salem Kiln Mark (-3% Trust)",
                "observation": "Ordinary manor bone china, and righting the cup smears the spill edge. What matters is the tea's temperature and the odd powder clinging to the dry inner rim.",
            },
            "m_polish_print": {
                "label": "Rub the silver tray rim lightly with your wool cuff to raise fingerprints",
                "title": "Smudged Potential Oil Marks (-4% Trust)",
                "observation": "Wool fabric smears any faint skin oils into an unreadable gray haze.",
            },
            "m_tray_check": {
                "label": "Leave the tray untouched and count the water rings on its surface",
                "title": "Supporting Note: Tea Served for One (+1% Trust)",
                "observation": "Only a single cup ring marks the silver—whoever brought the tray never sat down to drink with Arthur.",
            },
            "m_tray_weight": {
                "label": "Flip the silver tray to check for a concealed note beneath",
                "title": "No Concealment: Solid Hallmarked Silver",
                "observation": "Nothing beneath save the silversmith's hallmark stamp.",
            },
            "m_cap_pen": {
                "label": "Screw the loose cap back onto the fountain pen barrel",
                "title": "Disturbed Personal Effects (-3% Trust)",
                "observation": "Never tidy a crime scene. Fortunately, the nib can still be checked.",
            },
            "m_pen_ink": {
                "label": "Touch a blank slip corner to the nib to test if the ink is still wet",
                "title": "Supporting Note: Nib Crusted Bone-Dry (+1% Trust)",
                "observation": "Not a trace of wet ink transfers—an uncapped nib takes well over an hour to crust completely dry, casting further doubt on 22:30.",
            },
            "m_unscrew_barrel": {
                "label": "Unscrew the barrel to inspect the ink sac for a micro-will",
                "title": "Nothing Hidden: Ordinary Iron-Gall Ink Sac",
                "observation": "Just standard blue-black ink. Arthur had clearly been poised to write something before he collapsed.",
            },
        },
    },
    "cu_vent_vial": {
        "title": "Side-Corridor Dispensary Vent",
        "zones": {
            "louver_duct": "Dark Amber Vial Inside Louver Duct",
            "z_vent_window": "Frosted Leaded Corridor Window",
            "z_vent_floor": "Oak Landing Floorboards",
        },
        "methods": {
            "cotton_tweezers_extract": {
                "label": "Wrap tweezers in cotton cloth, extract the dark amber vial, and check its residue odor",
                "title": "Evidence Logged · Dark Amber Vial in Vent (Odorless Aconite)",
                "observation": "Two cloudy, intensely bitter drops remain inside the dark amber vial—carrying zero bitter-almond scent. It is concentrated, odorless medical aconite tincture, not cyanide.",
            },
            "m_vent_barehand": {
                "label": "Reach barehanded deep behind the iron louver slats to pull it out",
                "title": "Smudged Glass & Cut Knuckle (-6% Trust)",
                "observation": "Sharp sheet metal slices your knuckle and smears any oil residue on the glass. Pull back and choose a clean extraction method.",
            },
            "m_vent_candle": {
                "label": "Hold a kerosene lamp outside the grate for a quick look inside",
                "title": "Faint Glint: Dark Amber Glass Deep in the Duct",
                "observation": "A dark amber glint catches the flame behind the louvers, but you cannot identify the residue without carefully lifting it out.",
            },
            "m_win_latch": {
                "label": "Check the brass latch and inner frost for signs of forced entry",
                "title": "No Intruder: Unbroken Frost Seal",
                "observation": "Continuous frost coats the brass bolt—nobody climbed in through the second-floor window.",
            },
            "m_win_open": {
                "label": "Crack open the tall casement to look for snow tracks outside",
                "title": "Blizzard Draft Scatters Desk Papers (-4% Trust)",
                "observation": "Freezing snow blasts into the hall; Deputy Barton warns you firmly not to disturb the indoor temperature or papers.",
            },
            "m_floor_scuff": {
                "label": "Crouch with side light to check the waxed oak for drag marks",
                "title": "Routine Check: Boot Marks from Breaking the Door",
                "observation": "Only trampled boot scuffs from forcing the study door. The real hiding place sits inside the dispensary vent beside the bookcase.",
            },
        },
    },
    "cu_bridge": {
        "title": "Fireside Bridge Table",
        "zones": {
            "score_sheet": "Charcoal Score Sheet & Wood Pencil",
            "z_bridge_glass": "Cut-Crystal Whisky Tumbler",
            "z_bridge_window": "Blue-Back Linen Cards & Brass Ashtray",
        },
        "methods": {
            "transcribe_without_touching": {
                "label": "Leave the original untouched and transcribe every timestamped trick line by line",
                "title": "Evidence Logged · 21:55–23:05 Parlor Bridge Score Sheet",
                "observation": "The charcoal ledger neatly records each rubber: Thorne, Evelyn, and Clara cut the cards at 21:55 and remained in the ground-floor parlor continuously until 23:05.",
            },
            "snatch_score_sheet": {
                "label": "Snatch the score sheet straight off the baize into your pocket",
                "title": "Breach of Protocol (-12% Trust)",
                "observation": "Evelyn and Marcus immediately protest your high-handed seizure of household papers (-12% Trust).",
            },
            "m_check_cheat": {
                "label": "Inspect the card backs across the deck for subtle marking",
                "title": "Routine Check: Standard Blue-Back Linen Deck",
                "observation": "The card backs are spotless—nobody cheated at cards tonight. The critical evidence is the timestamps penciled onto the score sheet.",
            },
            "m_dip_finger": {
                "label": "Dip a finger into a guest's whisky glass and rub it to test for drugs",
                "title": "Uncouth Conduct · Cold Stare from Evelyn (-4% Trust)",
                "observation": "Poking a finger into a guest's tumbler looks deeply unprofessional; Evelyn shoots you a freezing glare from the hearth.",
            },
            "m_glass_check": {
                "label": "Lean over without touching to note the aroma and meltwater line",
                "title": "Supporting Note: Ordinary Scotch & Brandy",
                "observation": "All four tumblers hold ordinary spirits with no unusual bitterness.",
            },
            "m_parlor_snow": {
                "label": "Examine the splayed card sequence and empty brass ashtray",
                "title": "Routine Check: Clean Ashtray & Unmarked Cards",
                "observation": "The brass ashtray is spotless and the linen cards lie clean. What needs checking is the charcoal score sheet at the center of the table.",
            },
        },
    },
    "cu_cloakroom_trunk": {
        "title": "Cloakroom Paint Trunk & Hearth",
        "zones": {
            "silver_plate_kit": "Silver-Plate Reagent Bottle & Hearth Ash",
            "z_trunk_mantel": "Oil Paint Tubes & Bristle Brushes",
            "z_trunk_stairs": "Brass Clasp Scratches & Dark Fiber",
        },
        "methods": {
            "inspect_lock_and_bottle": {
                "label": {
                    "A": "Inspect the bottle level, label, and brass clasp closely without disturbing them",
                    "AP": "Lift the charred thick paper beside the hearth with brass tweezers, then compare the bottle and clasp",
                },
                "title": {
                    "A": "Evidence Logged · Pried Paint Trunk & Missing Cyanide",
                    "AP": "Evidence Logged · Scorched Bottle Label Scrap & Cashmere Fiber",
                },
                "observation": {
                    "A": "Fresh fine-wire pry marks score the brass clasp of Evelyn's Salem Gallery trunk. Inside, the labeled bottle of silver-plate potassium cyanide is visibly down by a small pinch of white crystals.",
                    "AP": "The cyanide bottle's label has been hastily scraped clean! Yet from the hearth ash you lift half a charred gilt 'Salem Gallery · Silver-Plate Cyanide' label scrap—and snagged in the pried clasp is a dark cashmere coat fiber dusted with silver salt.",
                },
            },
            "audit_hidden_catch": {
                "label": "Inspect the hidden inner velvet spring catch and wear direction inside the reagent bay",
                "title": "Act 3 Breakthrough · Only the Housekeeper Knew the Hidden Catch",
                "observation": "The outer wire scratches were sheer theater—the concealed inner velvet spring catch locking the cyanide bottle bears zero jimmy marks. Apart from Evelyn, only Housekeeper Grace, who tended the cloakroom daily, knew how to press it open silently.",
            },
            "m_trunk_pry": {
                "label": "Force the brass trunk clasp wider with a letter opener to rummage inside",
                "title": "Heavy-Handed Search · Marred Clasp Marks (-7% Trust)",
                "observation": "Your steel blade gouges straight across the delicate old marks, drawing an icy rebuke from Evelyn in the parlor.",
            },
            "m_trunk_smell": {
                "label": "Keep the lid closed and sniff around the trunk for chemical fumes",
                "title": "Masked Odor: Turpentine Overpowers Everything",
                "observation": "Heavy studio turpentine and resin drown out subtler clues. Inspect the reagent bottle, clasp, and hearth directly under the lens.",
            },
            "m_mantel_portrait": {
                "label": "Rummage through the tin paint tubes and stiff hog-bristle brushes",
                "title": "Routine Check: Ordinary Gallery Supplies",
                "observation": "Crusty oil pigment and strong turpentine—nothing unusual. Look closer at the corked white-powder bottle and the pried brass clasp.",
            },
            "m_stairs_barton": {
                "label": "Focus the lens closely on the fresh metal scratches and dark wool fiber on the clasp",
                "title": "Sign of Tampering: Wire Scratches & Dark Coat Fiber (+1% Trust)",
                "observation": "Bright fresh wire scratches cut across aged brass, with a dark overcoat fiber snagged on the tongue—now check the reagent bottle and hearth ash as well.",
            },
        },
    },
    "cu_vent_and_shrine": {
        "title": "Cellar Heating Shaft & Laundry Alcove",
        "zones": {
            "acoustic_vent": "Riveted Iron Return Shaft & Wine Rack",
            "laundry_shrine": "Miner's Brass Lamp Tag #13",
            "z_cellar_racks": "Empty Bordeaux Rack Bay & Wine Drops",
            "z_shrine_candle": "Dripping White Memorial Candle",
            "z_cellar_coalbin": "Anthracite Coal Bin",
        },
        "methods": {
            "acoustic_tap_and_floor_check": {
                "label": "Tap the iron duct louver lightly, noting the echo direction and floor dust",
                "title": "Evidence Logged · Cellar Heating Shaft Direct to Study",
                "observation": "The iron heating shaft rises straight into the second-floor study, carrying clear echoes; beside the Bordeaux rack lie fresh crate drag marks and red wine drops.",
            },
            "cotton_gloved_reverse_check": {
                "label": "Cradle the brass tag's rim through a clean cotton cloth and check both faces by candlelight",
                "title": "Evidence Logged · Miner Tag #13 Dying Inscription",
                "observation": "Scratched with an iron nail on the reverse of the brass tag are Thomas's dying words: 'Seepage note held back · Air pocket alive · Doctor came down.' Five years ago was no accident.",
            },
            "deep_clasp_crystal_check": {
                "label": "Probe the brass tag's clasp groove and lower edge under the lens with brass tweezers",
                "title": "Act 3 Breakthrough · Cyanide Micro-Crystals & Walnut Desk Nick",
                "observation": "Fine undissolved white crystals cling inside the top clasp groove—carrying a faint whiff of silver-plate potassium cyanide—while a fresh dark-walnut desk nick scores the lower brass rim. At 22:15 someone carried Miner Tag #13 into the study and held it before the dying master's eyes!",
            },
            "rip_black_cloth_open": {
                "label": "Yank off the black mourning ribbon and pocket the brass tag",
                "title": "Grave Disrespect (-15% Trust)",
                "observation": "Tearing the mourning cloth infuriates Grace Moreau; word of your callousness drops trust sharply (-15% Trust).",
            },
            "m_vent_bang": {
                "label": "Strike the iron duct hard to test how loudly it rings upstairs",
                "title": "Boom Echoes Upstairs · Barton Investigates (-5% Trust)",
                "observation": "The hollow shaft amplifies the clang straight into the study, alarming Deputy Barton upstairs. A gentle knuckle tap suffices.",
            },
            "m_vent_dust": {
                "label": "Wipe soot off the seam to read the foundry year plate",
                "title": "Routine Check: 1898 Cast-Iron Heating Duct",
                "observation": "Merely an old foundry stamp. Tap gently to test acoustics and inspect the floor beside the Bordeaux rack.",
            },
            "m_shrine_candle": {
                "label": "Gauge the wax drips piled beside the white memorial candle",
                "title": "Years of Vigil: Fresh Candle Lit Every Day",
                "observation": "Thick layers of cold wax show someone has tended this memorial for years—treat the relic with quiet respect.",
            },
            "m_racks_count": {
                "label": "Leave the bottles untouched and count the dust-free gaps on the lower rack",
                "title": "Missing Cases: Two Fresh Gaps in the Bordeaux Rack (+1% Trust)",
                "observation": "Two clean rectangular voids stand out amid cobwebs on the lowest tier, spotted with damp crimson wine drops—someone has been quietly hauling cases out.",
            },
            "m_shrine_wax": {
                "label": "Inspect the layered cold wax drips and soot trace on the stone ledge",
                "title": "Years of Vigil: Fresh Candle Lit Every Day",
                "observation": "Years of piled wax attest that someone never forgot the owner of the brass miner tag hanging above.",
            },
            "m_coal_rake": {
                "label": "Dig through the anthracite bin with a shovel for hidden items",
                "title": "Nothing Hidden: Ordinary Smokeless Coal",
                "observation": "Only soot on your gloves. The true relic hangs respectfully above on its black mourning ribbon.",
            },
        },
    },
    "cu_cellar_night_scene": {
        "title": "Cellar Steps Wet Snow Prints",
        "zones": {
            "wet_footprints": "Wet Oxford Shoe Prints & Stove Ash",
            "z_night_stairs": "Stone Steps Toward Courtyard Door",
            "z_night_candle": "Ajar Timber Door & Cast-Iron Hinges",
        },
        "methods": {
            "measure_snow_prints": {
                "label": "Crouch with side light to compare the shoe profile and dark specks along the heel",
                "title": "Evidence Logged · 03:15 Wet Snow Oxford Prints & Stove Ash",
                "observation": "A fresh trail of narrow gentleman's Oxford shoe prints leads from the cellar door toward the conservatory, each heel dusted with black stove ash—someone inside the house walked this path at 03:15.",
            },
            "m_print_step": {
                "label": "Plant your own shoe right beside the wet print to compare sizes",
                "title": "Nearly Smudged the Print Edge (-5% Trust)",
                "observation": "Your boot slips and blurs one corner of the slush. Measure footprints from a safe distance without stepping close.",
            },
            "m_print_wipe": {
                "label": "Blot the meltwater with a handkerchief to inspect the flagstone grain",
                "title": "Blotted Away Key Melt Outline",
                "observation": "Only specks of ash remain on that tile—examine the cleaner prints further along the steps instead.",
            },
            "m_stairs_bolt": {
                "label": "Inspect the inner iron bolt for jimmy marks",
                "title": "Inside Job: Unlocked from Within (+1% Trust)",
                "observation": "Zero pry marks on the bolt, yet fresh snow drifted through the crack—whoever slipped out at 03:15 lives under this roof.",
            },
            "m_candle_melt": {
                "label": "Examine the cast-iron hinges and bolt plate for forced entry",
                "title": "Lock Intact: Opened with a Key from Inside",
                "observation": "No forced scratches on hinges or latch; cold snow air seeps through the narrow gap left by someone from inside the manor.",
            },
        },
    },
    "cu_barograph": {
        "title": "Brass Recording Barograph",
        "zones": {
            "brass_drum": "Brass Drive Gears & Pen Linkage",
            "z_baro_glassdome": "Paper Drum & Barometric Trace",
            "z_baro_snowdrift": "Snow-Packed Conservatory Arches",
        },
        "methods": {
            "lens_gear_scratch_check": {
                "label": "Use the snow glare through the glass case to inspect the exposed brass gear teeth",
                "title": "Evidence Logged · Christmas Eve Barograph Forced Backwards",
                "observation": "Bright copper-wire scratches mark where the brass gears were forced backward to freeze the drum at 00:15 on Christmas Eve—the exact same tampering method used on the study clock.",
                "observation_pre_clock": "Bright copper-wire scratches mark where the brass gears were forced backward to freeze the drum at 00:15 on Christmas Eve—clearly tampered with on purpose.",
            },
            "m_baro_lift": {
                "label": "Lift the glass dome and nudge the gilded recording pen to test it",
                "title": "Smudged the Christmas Eve Chart (-7% Trust)",
                "observation": "The nib scores a stray violet streak across yellowed chart paper! Inspect delicate instruments through the glass.",
            },
            "m_baro_paper": {
                "label": "Read the steep pressure drop curve through the glass case",
                "title": "Weather Record: Ink Halts Abruptly at 00:15",
                "observation": "The pressure curve merely shows a winter cold front; the real anomaly sits on the exposed brass drive gears beside the drum.",
            },
            "m_dome_snow": {
                "label": "Study the violet ink line and exact stopping tick on the yellowed chart",
                "title": "Frozen Drum: Trace Halts at Dec 24, 00:15",
                "observation": "The smooth trace cuts off dead at 00:15 on Christmas Eve—shift the magnifier right onto the exposed brass drive gears.",
            },
            "m_drift_sill": {
                "label": "Check the glass case rim in the snow light for undisturbed dust lines",
                "title": "Crisp Snow Light: Ideal for Spotting Micro-Scratches",
                "observation": "Diffused white light off the snowpack illuminates the exposed brass gears cleanly—inspect the gears on the right.",
            },
        },
    },
    "cu_camera_negatives": {
        "title": "Old Archive Cabinet / Stove",
        "zones": {
            "film_canister": "M.V.-19 Film Canister / Stove Ash",
            "z_archive_alt": "Wax-Sealed Dossiers / Iron Hearth Tongs",
            "z_archive_stub": "Cracked Crimson Wax & Torn Note Corner",
        },
        "methods": {
            "red_paper_side_check": {
                "label": {
                    "A": "Shield it from bright light and inspect the canister seal and engraved lid",
                    "AP": "Use the cast-iron tongs to part the cooling ashes and lift out each remnant",
                },
                "title": {
                    "A": "Evidence Logged · Archive Safe M.V.-19 Film Canister",
                    "AP": "Evidence Logged · Charred M.V.-19 Brass Lid & Film Scraps in Stove",
                },
                "observation": {
                    "A": "Hidden in the iron safe's lower corner is a folding silver-halide film canister engraved 'M.V.-19', flecked with dark crimson study wax and a torn corner of a syndicate promissory stub.",
                    "AP": "The archive safe corner is empty, but the conservatory stove still holds warmth! Parting the ash with iron tongs yields unburned silver-halide film sprockets, a fresh bead of study crimson wax, and half a charred brass lid engraved 'M.V.-19'.",
                },
            },
            "open_canister_in_daylight": {
                "label": {
                    "A": "Twist the canister open toward the snowy window and pull out the film strip",
                    "AP": "Douse the glowing ashes with a pitcher of water and rummage through the wet soot",
                },
                "title": {
                    "A": "Catastrophic Exposure (-14% Trust)",
                    "AP": "Destroyed Fragile Remnants (-14% Trust)",
                },
                "observation": {
                    "A": "Daylight instantly fogs and ruins the unfixed silver-halide negatives; trust plummets (-14% Trust).",
                    "AP": "Cold water washes away brittle film scraps and loose crimson wax flakes; trust plummets (-14% Trust).",
                },
            },
            "m_canister_shake": {
                "label": {
                    "A": "Shake the canister to listen inside and pick at the red wax with your fingernails",
                    "AP": "Dig barehanded into the still-warm stove ashes for metal scraps",
                },
                "title": {
                    "A": "Careless Handling · Risked Damaging Seal & Film (-5% Trust)",
                    "AP": "Careless Handling · Risked Burns & Crushing Ash Remnants (-5% Trust)",
                },
                "observation": {
                    "A": "Shaking the canister and picking at the wax risks ruining both unfixed film and the seal impression. Handle it gently out of bright light.",
                    "AP": "Warm embers and brittle film crumble at bare touch; use the cast-iron hearth tongs to separate the remnants carefully.",
                },
            },
            "m_alt_inspect": {
                "label": "Leave undisturbed and inspect the wax seal crest or soot on the hearth tongs",
                "title": "Scene Match: Same Dark Crimson Study Wax (+1% Trust)",
                "observation": "Both the archive wax seals and the soot-crusted tips of the hearth tongs bear traces of the same dark crimson study wax—pointing to papers hastily hidden or burned.",
            },
            "m_stub_read": {
                "label": "Read the copperplate script on the torn paper edge and wax fracture without touching",
                "title": "Suspicious Remnant: Torn Promissory Stub & Fresh Wax",
                "observation": "Freshly fractured dark crimson wax pins down the torn edge of fine ledger paper; the key physical item sits inside the engraved metal canister to the left.",
            },
        },
    },
}

BUILTIN_REPLIES_EN: dict[str, tuple[str, str]] = {
    "victor_act3_done": (
        "...Grace?! So that's how Evelyn's gallery cyanide reached the cup... Five years of blood debts for Helena and Thomas, and she used even me as the fuse!",
        "His gold spectacles slip into his palm, face drained to ash",
    ),
    "victor_fallguy_cracked": (
        "...What?! Evelyn never left the bridge table between 21:55 and 23:05, and someone rifled her trunk?! Damnation! I owed Helena a life—I thought her daughter delivered the final blow and took the blame for her! I used only odorless aconite; someone else entered after ten!",
        "All color leaves his face behind the grate as his smug smirk shatters and his fingers claw the wood",
    ),
    "victor_fallguy_hold": (
        "Haven't I already signed a full confession, Mr. Moore? The tea, the clock, and the bitter-almond cyanide on the rim—all mine. The case is tidy; tell Deputy Barton to close the dossier and stop tormenting innocent people.",
        "Smirking coldly through the detention door, a strange resolve hiding behind his eyes",
    ),
    "victor_d2_done": (
        "...Marcus swears Arthur was still alive at 22:08 with zero almond scent?! Mr. Moore, I used odorless aconite, Marcus never touched cyanide, and three of us were at bridge—who else held a key to that study after 22:08?!",
        "His gold spectacles slip down his nose, genuine chill widening his pupils for the first time",
    ),
    "victor_detained": (
        "Now that I know Evelyn is innocent, I'll hang for nobody else's murder! I use only odorless aconite—pull my dark amber vial out of the corridor dispensary vent and find who really entered after ten!",
        "Hissing coldly through the detention grate, venom gleaming in his eyes",
    ),
    "victor_almond": (
        "...Bitter almonds? Quite an imaginative nose for a notary. A dying hearth cools tea fast enough; at 22:30, when the clock stopped, I was downstairs playing bridge with the ladies. Excuse me—I should see to Miss Evelyn.",
        "His gaze freezes for half a second at 'bitter almonds'; his right arm drops to shield his cuff as he turns toward the stairs",
    ),
    "victor_tea": (
        "Arthur always took a warm calming tea at night, and I brought it up from the kitchen as usual. He must have knocked the cup over when his heart failed; in a blizzard, spilled tea turns cold quickly. Examine the desk yourself if you doubt it.",
        "Unruffled, nudging his gold spectacles up his nose with measured poise",
    ),
    "victor_clock": (
        "The glass broke when Arthur struck the cabinet collapsing. Dim winter lighting makes ordinary cracks look sinister, Mr. Moore—I was downstairs playing bridge at 22:30. If you'll pardon me, I should check on our guests.",
        "Expression cooling, his left hand unconsciously straightening his right sleeve before turning downstairs",
    ),
    "victor_mine": (
        "Every medical certificate from Black Pine five years ago was duly filed with federal authorities—your own mentor, Mr. Ward, verified the entire dossier before signing. Dredging up settled history in a blizzard hardly befits a notary.",
        "His eyes turn ice-cold, voice smooth yet laced with quiet warning",
    ),
    "victor_default": (
        "Mr. Moore, Deputy Barton is standing right at the stairs. When the clock stopped at 22:30 I was playing bridge in the ground-floor parlor; Arthur succumbed to terminal heart failure. No need to conjure ghosts in a snowstorm.",
        "Adjusting his gold spectacles with an impenetrable expression",
    ),
    "marcus_broken": (
        "...Fine, I admit it all! I photographed the will at 16:30, slipped in at 22:02 for the addendum, burned the canister, and packaged the backdated autopsies five years ago! But I'm too greedy to risk the gallows—at 22:08 Arthur was STILL breathing and there was NO almond smell! You caught the wrong killer!",
        "His tortoiseshell glasses slip down his nose as he shouts desperately under Deputy Barton's guard",
    ),
    "marcus_d1_redacted": (
        "Since our notary seal is duly executed, I naturally honor my word. My signed deposition states plainly that at 21:46 on the upstairs landing I heard study glass smashed head-on and the latch click shut. I trust it aids your inquiry.",
        "Tucking his fountain pen neatly away with effortless poise",
    ),
    "marcus_d1_offer": (
        "Since you've seen the study was no simple accident, I did catch a crucial sound on the upstairs landing. By the clock, though, I stepped into the archive wing right after on an unrelated private escrow errand for a Salem Port client. Under Northern Notary Statute, seal that private commercial clause out of the public record, and I will formally sign the exact timestamp of that crash upstairs.",
        "Adjusting his tortoiseshell spectacles, lowering his voice to study you intently",
    ),
    "marcus_d1_default": (
        "I remained in the archive wing reviewing trust papers and never entered the upstairs study—nor have I any private stake in the old mine inquiry. Passing upstairs earlier, I did think I heard a dull impact; once you determine what actually happened in the study, let us compare notes privately.",
        "Hands folded atop his rosewood cane, every syllable measured and courteous",
    ),
    "marcus_d2_l0": (
        "Merely Thorne raving behind a locked door, Mr. Moore. Cold tea and stray dust prove neither a second intruder nor any link to me—when you can produce a hard pharmacological contradiction, open your folio then.",
        "Brushing faint snow from his cashmere sleeve with unhurried composure",
    ),
    "marcus_d2_l1": (
        "If cyanide truly entered that cup separately, then I must speak plainly: at 22:03 I saw Evelyn hurrying down the stairs clutching her skirts! That silver-plate cyanide in the gallery trunk is hers—I stayed quiet only to spare the family name!",
        "Letting out a theatrical sigh while casting a sharp sideways glance toward the parlor",
    ),
    "marcus_d2_l2_trackA": (
        "Even if the bridge ledger clears Evelyn, so what? Mr. Moore, my ten minutes between 22:00 and 22:10 sit behind the confidentiality seal YOU stamped last night! Under statute you cannot cite it—unless you convince Deputy Barton to revoke my privilege for fraud!",
        "Color draining from his cheeks as he clings to the notary seal as his final shield",
    ),
    "marcus_d2_l2_clean": (
        "Preposterous! Thin conjecture cannot indict a senior Salem Port solicitor. Northern circuit courts demand a closed chain of proof—if you truly hold one, open your folio and summon Deputy Barton!",
        "Knuckles turning white, a brittle tremor creeping beneath his baritone",
    ),
    "clara_refuse_black": (
        "Black out my statement? No, Mr. Moore! I have no hidden crime—only five years of guilt over Thomas's seepage warning being intercepted. Please record every word of mine plainly, unredacted.",
        "Eyes reddening yet spine straight, refusing without hesitation",
    ),
    "clara_d1_break": (
        "Something WAS wrong with the tea?! At 21:40, when I brought the £420 customs dispatch upstairs, I heard Mr. Greystone complain through the door only that Thorne's hot tea was 'throat-searingly bitter'—there was NO almond smell in the hall! I truly had no idea during bridge!",
        "Trembling as she hands over the dispatch slip, glancing anxiously toward Evelyn by the hearth",
    ),
    "clara_d2": (
        "I lay awake all night and suddenly remembered—the morning after Christmas Eve, when copying conservatory weather logs, the brass barograph was frozen at 00:15 with fresh wire scratches forced against its gears. I thought it jammed back then; now it chills my blood.",
        "Clutching her handkerchief as she presses the Christmas Eve weather log into your hand",
    ),
    "clara_d1_default": (
        "Mr. Moore, I did take urgent papers upstairs before the card game, but Dr. Thorne met me coldly at the door... Too many ears in the parlor right now. Please examine the study first—if you find anything amiss, tell me.",
        "Hugging her leather shorthand folio tight, darting a nervous glance toward the stairs",
    ),
    "evelyn_act3_catch": (
        "Marcus never touched my cyanide?! ...Good Lord, Mr. Moore, check the hidden velvet spring catch inside my paint trunk! Those outer wire scratches were theater—apart from me, only Housekeeper Grace, who tends my cloakroom daily, knew how to press it open!",
        "Every drop of color drains from her face as she stares toward the cellar steps in disbelief",
    ),
    "evelyn_l1_d2": (
        "Marcus dares claim he saw me on the stairs at 22:03?! The bridge score sheet proves I never left the parlor table between 21:55 and 23:05! And five years ago my mother Helena complained Thorne's aconite tonic burned her throat the very same way!",
        "Eyes flashing cold fire as she slaps the bridge score sheet against the mahogany table",
    ),
    "evelyn_l1_d1": (
        "I have told you everything I saw: at the 21:55 cut, curved slivers of thick glass clung to Thorne's right cuff, yet he carried not a trace of bitter-almond odor. Make of that what you will, Mr. Moore.",
        "Spinning a spade card between slender fingers, cool and composed",
    ),
    "evelyn_pressured_block": (
        "Save your breath, Mr. Moore. Thorne just reminded me about my gallery bills, and half this house already eyes me with suspicion—until you even check what happened to my paint trunk in the cloakroom, don't expect me to stick my neck out!",
        "Snapping her cards shut with a cold laugh, guard raised like frost",
    ),
    "evelyn_d1_break": (
        "...So I tangled her hearing about bitter tea with learning of poison later—and misjudged Clara! If someone tampered with my paint trunk in the cloakroom, I'm done staying quiet: at the 21:55 cut, curved thick-glass slivers clung to Thorne's right cuff, with zero bitter-almond odor!",
        "Creasing the spade card sharply in half, her gaze turning razor-bright",
    ),
    "evelyn_d1_default": (
        "Yes, I argued with Arthur before dinner over my gallery note, and yes, my cloakroom trunk holds restoration chemicals—yet after dinner I never left the card table! Clara, meanwhile, sat strangely mute all evening; who knows what she was hiding?",
        "Tracing the crystal rim aloofly, cutting a cool sideways look toward Clara",
    ),
    "oliver_act3_stairs": (
        "G-Good heavens! Marcus truly came down at 22:08?! I passed the stairs with my kettle right as he hurried down—and coming back from bringing you hot water at 22:10, at 22:15 I saw Mistress Grace walking quietly upstairs toward the study with her kerosene lamp!",
        "Going sheet-white, dropping his towel as his voice drops to a trembling whisper",
    ),
    "oliver_d2_trackB": (
        "M-Mr. Moore... I had too much to drink last night! Promissory note at the Old Oak? Mr. Marcus? I swear I never saw any such thing—my head's a fog! Please stop hounding a poor cook!",
        "Eyes darting nervously, wringing his apron hem as he retreats half a step",
    ),
    "oliver_d2_trackA": (
        "Ooh... At quarter past three someone struck me from behind down in the cellar and tore out the page where I jotted the Old Oak dates! Through the blur I only saw gentleman's Salem Oxfords heading out toward the conservatory!",
        "Clutching his bandaged head, trembling as he points toward the rear cellar door",
    ),
    "oliver_d1_l0": (
        "At 21:30 Dr. Thorne came to the kitchen himself for the master's hot tea and borrowed my small brass walnut hammer off the counter! As for 22:10, I was bringing you hot water in the west parlor—you can vouch for me yourself! More than that... I daren't say!",
        "Rubbing his hands nervously, subtly shielding a fresh red-wine stain on his apron",
    ),
    "oliver_d1_l2": (
        "I signed every word truthfully: at 21:45 I heard the collapse and cup shatter upstairs clear as day through the cellar vent! And last month at the Old Oak Tavern, through the screen, I saw Marcus take a £2,000 Northern Syndicate note!",
        "Letting out a long breath, dropping his voice to spill the tavern secret",
    ),
    "oliver_d1_offer": (
        "Have mercy, Notary! I ran up card debts in Greystone and did a foolish thing in the cellar tonight—yet I swear I heard the exact moment upstairs through the vent! You hold a federal notary seal: black out my private cellar blunder so the circuit court never sees it, and I'll sign every word I heard!",
        "Cold sweat beading at his temples, twisting his apron in desperate plea",
    ),
    "grace_d1_l0_open": (
        "If you have the nerve to dig into Black Pine and Lady Helena, I'll give you your first thread: the night Mistress Helena died, Thorne forced me to dump a bowl reeking of odorless bitter aconite. And tonight at 21:49 I saw a white coat shove an empty bottle into the upstairs dispensary vent!",
        "Lowering her kerosene lamp, the iron frost in her gaze thawing a fraction",
    ),
    "grace_d1_l0_cold": (
        "Another polished notary from Salem Port? Five years ago your grand auditor signed off on forged autopsies and buried thirteen Black Pine miners as an 'accident.' Until I see you actually investigate that mine, I have nothing to say.",
        "Gripping her black apron hem, measuring you with cold distrust",
    ),
    "grace_d1_l1_open": (
        "You treated Thomas's lamp tag with respect—you haven't shamed Mr. Ward's name. At 22:15 I slipped into the study for old ledgers: Arthur was already cold, the spilled tea smelled of bitter almonds, yet the shattered clock already stood ahead at 22:30! And Marcus handled the backdated legal bundle five years ago!",
        "Knuckles pale around the yellowed mine ledger index she hands to you",
    ),
    "grace_d1_l1_hint": (
        "Have you checked what's hidden in the upstairs dispensary vent? And the miner's relic kept beside the coal bin in the laundry—look if you wish, but handle the dead with reverence. Come back when you understand what it says.",
        "Casting a cool, meaningful glance toward the dim laundry alcove",
    ),
    "grace_d1_l2": (
        "I've given you the mine ledgers and what I saw in the study at 22:15. Deputy Barton guards the stairs—put your dossier in order before the snow swallows every trace, and don't let the schemers slip free.",
        "Tightening her grip on the kerosene lamp, stern and unwavering",
    ),
    "grace_act3_exposed": (
        "...Mr. Ward's protégé truly spared no guilty hand—not even mine. Five years ago Arthur ordered the shaft sealed over Thomas, forced Thorne to poison Helena, and Marcus backdated the file. At 22:15 I held up Tag #13 and settled their debt. Here are the master keys; write your verdict.",
        "Unclipping the brass manor master keys and laying them calmly beside Miner Tag #13",
    ),
    "grace_act3_stand": (
        "A cornered Salem Port solicitor will spin any lie to dodge the noose. With five years of Black Pine blood debts finally answered, Mr. Moore, will you indict an old housekeeper over lantern light and a dead miner's tag? If you hold a closed chain, take it to Deputy Barton.",
        "Her hand on the kerosene lamp never wavers as she meets Lyndon's gaze like cold iron",
    ),
    "grace_act3_calm": (
        "Both Thorne and Marcus are under Deputy Barton's lock, and Arthur has met his reckoning—thirteen Black Pine souls and Mr. Ward's honor have waited five winters for this dawn. The storm will break soon, Mr. Moore; you may safely close your folio.",
        "Smoothing her black apron, a quiet finality resting in her eyes",
    ),
    "grace_d2_l2": (
        "Five years ago Thorne gave morphine underground and backdated autopsies while Marcus wrapped the Trinity Bank papers—and tonight the partners turned on each other! Barton's right outside; let no procedural loophole save Marcus!",
        "Face set like iron, fingers closed firmly over the manor master keys",
    ),
}

PRESS_DRAMATIC_EN: dict[tuple[str, str], str] = {
    ("victor", "L0"): "Color drains from Thorne's face as Evelyn's parlor alibi and rifled trunk shatter his assumption! He retracts his fall-guy confession on the spot, swearing he used only odorless aconite and someone else delivered the cyanide after ten!",
    ("clara", "L0"): "Clara steadies her breathing and gives up the truth: at 21:40 she heard Arthur complain only that Thorne's hot tea was 'throat-searingly bitter'—with zero almond scent—and hands over the customs dispatch.",
    ("evelyn", "L0"): "Evelyn clears her timing misjudgment of Clara and testifies: at 21:55, curved thick-glass slivers clung to Thorne's right cuff, with not a trace of bitter-almond odor!",
    ("evelyn", "L1"): "Evelyn turns pale: if Marcus never touched her cyanide, the outer wire marks were a decoy—only Housekeeper Grace, who tended her cloakroom daily, knew how to press the hidden inner velvet catch!",
    ("oliver", "L0"): "Oliver admits Thorne took the hot tea and borrowed the brass walnut hammer at 21:30, though he remains tight-lipped about the cellar vent and Old Oak Tavern.",
    ("oliver", "L1"): "Oliver's resistance crumbles—he gives up the 21:45 cellar vent testimony and the Old Oak Syndicate £2,000 note (and on the clean track, confesses Marcus coerced him at 03:15 to feign amnesia!).",
    ("oliver", "L2"): "Oliver gasps in horror: he saw Marcus hurry down the stairs at 22:08, and after bringing Lyndon hot water at 22:10, at 22:15 he saw Housekeeper Grace carrying her kerosene lamp quietly up toward the study!",
    ("grace", "L0"): "Grace concedes Helena's odorless aconite bowl five years ago and the white coat stuffing a vial into the dispensary vent at 21:49, while still holding back her final trump.",
    ("grace", "L1"): "Grace hands over her 22:15 ahead-of-time clock statement and the five-year-old backdated conspiracy—quietly concealing what really happened in that room at 22:15.",
    ("grace", "L2"): "Grace's hand pauses on her kerosene lamp; she releases a slow breath, neither pleading nor lying further, awaiting your final dossier before Deputy Barton.",
    ("marcus", "L0"): "Marcus's face hardens, then twists into a cold counterattack: 'If cyanide entered separately, I saw Evelyn hurrying down the stairs at 22:03—the silver-plate cyanide came straight from her gallery trunk!'",
    ("marcus", "L1"): "The bridge score sheet shatters his frame-up on the spot! Pale-faced, Marcus retreats behind procedural immunity and demands direct proof tying him to the study.",
    ("marcus", "L2"): "Marcus collapses, confessing to stealing the will at 22:02, burning the canister, and packaging the backdated Trinity Bank files—yet swears desperately that at 22:08 Arthur was still alive with zero almond odor!",
}

NIGHT_EPIPHANIES_EN: dict[str, str] = {
    "clara": "After a sleepless night it hits her at dawn: the forced study clock matches the copper-wire reverse scratches on the Christmas Eve conservatory barograph—and at 21:40 the hot tea was only bitter, never almond-scented!",
    "grace": "Dawn clarity: Helena's odorless aconite bowl five years ago, the white coat on Christmas Eve, the 21:49 dispensary vial, and the 22:15 ahead-of-time clock—Thorne only ever used odorless aconite, so a second hand struck with cyanide!",
    "evelyn": "Dawn realization: her late mother Helena also complained Thorne's aconite tonic burned her throat; if Thorne never touched bitter almonds, whoever stole her gallery cyanide lies outside the three bridge players!",
}

ENDINGS_EN: dict[str, tuple[str, str]] = {
    "END_04_BACKFIRE_PRISONER": (
        "Ending IV · Deputy Barton's Suspension Order",
        "The blizzard still seals the peak, yet distrust inside the hall overtook due process first.\n\n"
        "Grim-faced, Federal Escort Deputy Barton confiscates your brass notary seal, formally suspends your investigative authority, and confines you to the west parlor until the Day 6 steam snowplow clears the pass. The study clock stays frozen at 22:30 while every layer of the truth sinks back beneath the snow.",
    ),
    "END_01A_ABSOLUTE_LAW_CLEAR": (
        "Ending I-A · Unstained Law, Threefold Truth (True Lawful Ending)",
        "From Dr. Thorne's misplaced fall-guy confession, through Marcus's desperate 22:08 seven-minute gap, down to the cyanide micro-crystals inside brass Miner Tag #13—you refused every tidy half-truth and stripped the case to the bone.\n\n"
        "In the stone cellar, Grace Moreau calmly sets the manor master keys beside her brother's relic: 'Mr. Ward's protégé truly spared no guilty hand—not even mine.'\n\n"
        "When the Day 6 snowplow clears the bridge, Thorne, Marcus, and Grace all answer before the Salem Port circuit court. Black Pine Mine and Lady Helena's murder are reopened in full, vindicating Mentor Jonathan Ward under absolute due process.",
    ),
    "END_01A_BROKEN_SEAL_LAW": (
        "Ending I-A · Through Snow and Seal, Full Justice (True Lawful Ending)",
        "Despite the stark wax seals pressed into your folio along the way, you pierced every layer of deceit—from Thorne's misplaced fall-guy plea and Marcus's stolen will down to Grace Moreau's quiet 22:15 reckoning.\n\n"
        "Grace sets down the brass master keys without complaint. On Day 6 the circuit court takes Thorne, Marcus, and Grace into custody; Black Pine Mine and Lady Helena's death are laid bare, clearing Mentor Jonathan Ward's name at last.",
    ),
    "END_01B_BLIZZARD_MERCY_SEAL": (
        "Ending I-B · Sealed in the Blizzard (Hidden Black-Pen Moral Ending)",
        "You uncovered all three layers of Greystone Manor: Thorne's 21:40 odorless aconite and rigged clock, Marcus's 22:02 theft of the will, and Grace Moreau's quiet 22:15 execution with her brother's Miner Tag #13 to avenge Black Pine and Lady Helena.\n\n"
        "Thorne and Marcus stand under armed arrest, the backdated Trinity Bank bundle and Miner Tag #13 clear Mentor Jonathan Ward's honor in Salem Port—and beside the guttering memorial candle, you open your folio and strike one final, irreversible bar of black notary ink across the 22:15 page.\n\n"
        "When the Day 6 snowplow clears the bridge, Grace folds the black mourning cloth into her coat, meets Ward's protégé's eyes one last time, and walks quietly away into the white dawn.",
    ),
    "END_02_HALF_TRUTH_EXECUTIONER_WALKS": (
        "Ending II · Mantis and Oriole Caught, Executioner Walks (Half-Truth Ending)",
        "Deputy Barton closes your folio with five-year conspirators Thorne and Marcus both under lock; Black Pine's forged autopsies are exposed and Mentor Jonathan Ward's name is cleared.\n\n"
        "From his holding cell Marcus still shouts that Arthur was breathing at 22:08 with no almond odor—yet no one pursues those missing seven minutes. As the Day 6 snowplow carries the two men down the pass, Housekeeper Grace quietly lifts brass Miner Tag #13 from its alcove, slips it into her pocket, and walks out alone into the morning snow.",
    ),
    "END_03A_FALSE_CLOSURE_FALLGUY": (
        "Ending III-A · A Tidy Confession (Day 2 False Closure · Fall-Guy Trap)",
        "Accepting Dr. Thorne's cool, all-inclusive confession, you sealed a seemingly airtight dossier for Deputy Barton. On Day 6 Thorne rode down to Salem Port with an inscrutable half-smile, as though every question had been answered.\n\n"
        "[Seven Days Later · Urgent Wire from Salem Port Forensic Office]\n"
        "'TOXICOLOGY ANOMALY: Thorne's kit and vent vial contain ONLY odorless aconite; Arthur Greystone's stomach holds pure silver-plate potassium cyanide administered after 22:00. Who was Dr. Thorne willing to mount the gallows to protect?'\n\n"
        "(Tip: Roll back or start a new investigation, reject early closure, and probe the aconite-vs-cyanide contradiction!)",
    ),
    "END_03_ESCAPED_FINISHER": (
        "Ending III-B · Fall-Guy Detained, True Hands Free",
        "At 08:00 on Day 6 the steam snowplow whistles across the stone bridge. Deputy Barton leads away only Dr. Thorne, who claimed full blame—while Marcus Vance departs untouched and the silent 22:15 executioner vanishes without a trace into the morning mist.",
    ),
    "END_05_BLIZZARD_COLD_CASE": (
        "Ending V · Snow Cleared, Cold Case Filed",
        "Five blizzard nights have run out. At 08:00 on Day 6, the steam snowplow clears the arched suspension bridge and the circuit-court escort ascends the peak.\n\n"
        "Without a closed notarized chain of proof, Deputy Barton has no legal grounds to detain any guest. Arthur Greystone's death is entered under Dr. Thorne's certificate as sudden heart failure; every culprit departs Greystone Manor unscathed, and Jonathan Ward's five-year-old grievance stays buried under the snow.",
    ),
}

FACET_EN: dict[str, str] = {
    "黑松矿难秘史": "Black Pine Conspiracy",
    "核心罪行": "Core Crime",
    "两代毒案前情": "Prior Poisoning",
    "作案惯用毒物": "Signature Poison",
    "平安夜气压计伪造": "Dec 24 Barograph Tamper",
    "作案真迹": "Crime Trace",
    "公开口供": "Public Claim",
    "死时主张": "Time-of-Death Claim",
    "人际筹码": "Personal Leverage",
    "辛迪加受贿": "Syndicate Bribe",
    "底片隐患": "Film Liability",
    "借钟补刀真迹": "Borrowed-Clock Kill",
    "私罪把柄": "Private Leverage",
    "关键听觉证词": "Key Acoustic Witness",
    "公开伪装": "Public Facade",
    "当下心理": "Current Mindset",
    "亡母旧事": "Late Mother Memory",
    "画箱毒源": "Trunk Reagent Source",
    "争吵前情": "Prior Quarrel",
    "关键目击证词": "Key Visual Witness",
    "双时态误判": "Bitemporal Misjudgment",
    "对克拉拉怀疑": "Suspicion of Clara",
    "黑松矿难旧伤": "Black Pine Guilt",
    "平安夜气压计异常": "Dec 24 Barograph Anomaly",
    "机要档案": "Confidential Records",
    "案发夜关键见闻": "Key Night Observation",
    "化学气味盲区": "Olfactory Blindspot",
    "桥牌局经过": "Bridge Game Account",
    "酒馆见闻": "Tavern Witness",
    "厨房见闻": "Kitchen Witness",
    "自身不在场证明": "Own Alibi",
    "案发夜目击": "Murder-Night Sighting",
    "超前停钟铁证": "Ahead-of-Time Clock Proof",
    "后台施压": "Background Pressure",
    "世界推进": "World Tick",
    "幕后暗涌": "Async Intrigue",
    "索恩威胁": "Thorne Threat",
    "谈判私罪关联": "Negotiated Leverage",
    "克拉拉耳语": "Clara Whisper",
    "现场对话": "Dialogue",
    "看押室反咬": "Detention Outburst",
    "乌头无臭宣言": "Odorless Aconite Claim",
    "晚茶说辞": "Evening Tea Excuse",
    "黑松矿难": "Black Pine Mine",
    "双时态修正": "Bitemporal Revision",
    "红笔指证": "Red-Pen Press",
    "防线击穿": "Defense Broken",
    "封口契约": "Redaction Seal",
    "终局破防": "Final Breakthrough",
    "清晨顿悟": "Dawn Epiphany",
    "跨夜巩固": "Sleep Consolidation",
    "凌晨翻供": "03:15 Outburst",
    "凌晨暗动": "03:15 Covert Move",
    "黑笔盾牌": "Seal Shield",
    "夜间封口同盟": "Overnight Hush Pact",
    "海伦娜旧愧": "Helena Guilt",
    "顶罪误判": "Fall-Guy Misbelief",
    "主动顶罪": "Fall-Guy Confession",
    "看押室口供": "Detention Statement",
    "顶罪翻供": "Fall-Guy Retraction",
    "潜入偷遗嘱真迹": "Will-Theft Trace",
    "画箱氰化钾隐患": "Trunk Cyanide Risk",
    "楼梯转角目击": "Stairs Sighting",
    "毒源取药真迹": "Poison Retrieval Trace",
    "静默执刑真迹": "Silent Execution Trace",
    "暴雪封缄": "Blizzard Mercy Seal",
}

XRAY_BLOCK_TEXT_EN: dict[str, str] = {
    "索恩五年前奉亚瑟之命下井注射过量吗啡灭口工头托马斯并倒签十三份矿难尸检报告联手马库斯骗过沃德":
        "Five years ago under Arthur's orders Thorne went underground, silenced foreman Thomas with morphine, backdated 13 autopsies, and partnered with Marcus to deceive Ward.",
    "索恩五年前受亚瑟胁迫以无臭苦乌头毒杀海伦娜主母且因临终托孤深愧于伊芙琳向来绝不使用苦杏仁味氰化物":
        "Five years ago Arthur coerced Thorne into poisoning Lady Helena with odorless aconite; burdened by her dying plea to protect Evelyn, Thorne strictly never touches almond-scented cyanide.",
    "索恩以一楼桥牌局作掩护并攥紧画廊汇票底单当众咬定亚瑟死于座钟停摆时刻的突发心衰":
        "Thorne uses the parlor bridge game as cover, holds Evelyn's gallery bill as leverage, and publicly insists Arthur died of heart failure when the clock stopped.",
    "索恩撞门闻见茶杯苦杏仁味误判系伊芙琳替亡母补刀决意若败露便扛下全罪替海伦娜之女顶缸":
        "Smelling bitter almonds upon breaking in, Thorne misjudges that Evelyn finished Arthur for her late mother and resolves to shoulder full blame for Helena's daughter if exposed.",
    "索恩凌晨在看押室反常签下全罪认供书将苦杏仁氰化钾一并揽在自己头上企图替伊芙琳顶罪并催促早日封卷":
        "At 03:15 in detention Thorne strangely signs a full confession claiming the bitter-almond cyanide too, trying to take the fall for Evelyn and hurry closure.",
    "索恩得知伊芙琳全程打桥牌且画箱遭窃后彻底推翻替伊芙琳顶罪的旧误判当场撤回全罪认供嘶吼自己仅用无臭乌头另有十点后真凶":
        "Learning Evelyn never left the bridge table and her trunk was rifled, Thorne overturns his fall-guy misbelief, retracts his full confession, and roars he used only odorless aconite.",
    "马库斯牌局期间持副匙潜入书房窃走新遗嘱附页离去时亚瑟尚存一息且茶杯毫无苦杏仁味其因畏死罪绝未下毒补刀":
        "During bridge Marcus used a spare key to steal the new will addendum from the study; when he left Arthur was still breathing with zero almond odor, and fearing the gallows he never poisoned him.",
    "马库斯恐偷遗嘱行踪与画箱氰化钾瓶签牵连自己决定扮成热心盟友诱骗封口黑笔并推索恩或伊芙琳顶罪":
        "Fearing his will theft and trunk contact will implicate him in murder, Marcus resolves to play helpful ally, lure a Black-Pen seal, and pin the murder on Thorne or Evelyn.",
    "伊芙琳追忆亡母抱怨乌头安神酊刺喉且随身画箱存有洗银版氰化钾唯有贴身老管家熟悉内层暗扣按法":
        "Evelyn recalls her late mother complaining Thorne's aconite burned her throat, and keeps silver-plate potassium cyanide in her paint trunk whose hidden inner catch only Housekeeper Grace knows.",
    "奥利弗送铜壶热水途经楼梯转角先瞥见马库斯仓促下楼后又看见老管家格蕾丝提着煤油灯独自悄声走上二楼书房方向":
        "Carrying hot water past the stairs, Oliver first saw Marcus hurry downstairs and later saw Housekeeper Grace carry her kerosene lamp quietly up toward the study.",
    "格蕾丝暗藏亲弟刻字第十三号黄铜矿灯牌并亲历海伦娜暴毙夜洞悉索恩仅用无臭苦乌头且誓向矿难三元凶清算血债":
        "Grace hides her late brother's inscribed Miner Tag #13, witnessed Helena's odorless aconite bowl, and vows to settle the Black Pine blood debt against all three culprits.",
    "格蕾丝平安夜巡夜目击穿白大褂身影离开档案偏厅且次晨气压计停摆由此预判遗嘱之夜将生剧变":
        "On Christmas Eve patrol Grace saw a white coat leave the archive wing before the barograph stopped, anticipating upheaval on the night of the new will.",
    "格蕾丝借熟悉画箱内层暗扣无声取走洗银版氰化钾并留外扣假划痕随后巡楼目击白大褂将空药瓶塞入通风百叶口":
        "Using the trunk's hidden inner catch, Grace silently took silver-plate cyanide and left decoy outer scratches, later spotting a white coat hiding a vial in the dispensary vent.",
    "格蕾丝深夜持总匙潜入书房见亚瑟尚存一息遂举起十三号矿灯牌亲手喂下氰化钾补刀并借公证人之手清算索恩与马库斯":
        "Late at night Grace slipped into the study with her master key, held up Miner Tag #13 before the still-breathing Arthur, delivered the cyanide finish, and left Thorne and Marcus to Lyndon's dossier.",
    "林登落下暴雪封缄黑墨：[REDACTED]（依法外默许永久封缄格蕾丝 22:15 执刑记录）":
        "Lyndon struck the Blizzard Mercy Seal: [REDACTED] (permanently sealing Grace's 22:15 execution record).",
    "林登落下暴雪封缄黑墨：[REDACTED]（依法外默许永久封缄格蕾丝 特定时刻 执刑记录）":
        "Lyndon struck the Blizzard Mercy Seal: [REDACTED] (permanently sealing Grace's 22:15 execution record).",
    # Pre-ingested 26 blocks
    "索恩五年前下井注射过量吗啡灭口工头托马斯并倒签十三份矿难尸检报告联手马库斯骗过沃德":
        "Five years ago Thorne went underground, silenced foreman Thomas with morphine, backdated 13 autopsies, and partnered with Marcus to deceive Ward.",
    "索恩五年前以无臭高浓苦乌头安神酊毒杀海伦娜主母且向来绝不使用带苦杏仁味的氰化物":
        "Five years ago Thorne poisoned Lady Helena with odorless concentrated aconite tincture and strictly never touches almond-scented cyanide.",
    "索恩平安夜潜入档案偏厅窃走沃德免责原件并逆拨卡死温室铜盒气压计伪造寒潮冻裂":
        "On Christmas Eve Thorne stole Ward's exoneration file from the archive wing and forced the conservatory barograph gears backward to fake frost damage.",
    "索恩投下无臭苦乌头碱后误判亚瑟已死遂拨快座钟砸裂钟玻璃致右袖口溅屑并将乌头空瓶塞入通风口":
        "After dosing the tea with odorless aconite, Thorne mistook Arthur for dead, forced and smashed the clock (getting glass dust on his right cuff), and hid the vial in the vent.",
    "索恩以一楼桥牌局作掩护并攥紧画廊汇票底单当众咬定亚瑟死于座钟停摆时刻的突发心衰且不知另有他人入室":
        "Thorne uses the parlor bridge game as cover, holds Evelyn's gallery bill as leverage, insists Arthur died of heart failure when the clock stopped, and knows nothing of a second intruder.",
    "马库斯五年前明知索恩倒签十三份矿难尸检仍封装圣三一法务包诱骗沃德签字核销":
        "Five years ago Marcus knowingly packaged Thorne's 13 backdated autopsies into the Trinity Bank legal bundle to trick Ward into signing.",
    "马库斯在老橡木酒馆收受北境矿业辛迪加二千金镑不记名本票并承诺窃取暗脉图与遗嘱底稿":
        "At the Old Oak Tavern, Marcus accepted a £2,000 bearer note from the Northern Mining Syndicate in exchange for the silver-cobalt vein map and draft will.",
    "马库斯傍晚用折叠银盐相机偷拍旧遗嘱并将刻有律所编号的备用暗盒遗落于档案偏厅铁柜暗角":
        "Before dinner Marcus photographed the old will with a folding silver-halide camera and accidentally left the engraved M.V.-19 spare canister in the archive safe.",
    "马库斯预先盗取伊芙琳画箱洗银版氰化钾并在牌局期间持副匙潜入书房发现亚瑟尚有一息遂借假钟氰化补刀且将余粉弹入侧翻干杯内壁":
        "Marcus stole silver-plate potassium cyanide from Evelyn's trunk, entered the study during bridge with a spare key, found Arthur still alive, finished him under the rigged clock, and flicked excess powder onto the dry overturned cup rim.",
    "马库斯替塞伦港客户在档案偏厅取走私押胶卷与火漆印鉴":
        "Marcus retrieved private escrow film negatives and a wax seal in the archive wing for a Salem Port client.",
    "马库斯在二楼长廊听见书房厚玻璃砸裂与门锁扣合声且彼时牌局正酣走廊空无一人":
        "Marcus heard thick study glass smashed and the door latch snap on the upstairs landing while the bridge game was in full swing and the hall stood empty.",
    "马库斯忌惮配枪副官决定扮演热心盟友诱骗林登以封口黑笔遮盖关键十分钟行踪并推索恩或伊芙琳顶罪":
        "Wary of armed Deputy Barton, Marcus resolves to play helpful ally, lure Lyndon into blacking out his crucial ten-minute gap, and pin the murder on Thorne or Evelyn.",
    "伊芙琳追忆亡母生前抱怨乌头安神酊刺喉且随身衣帽间画箱存有塞伦画廊洗银版氰化钾晶体":
        "Evelyn recalls her late mother complaining Thorne's aconite tonic burned her throat, and keeps silver-plate potassium cyanide crystals in her cloakroom gallery trunk.",
    "伊芙琳傍晚求赎八千金镑高息押契遭亚瑟严词拒绝爆发激烈争吵":
        "Before dinner Evelyn begged Arthur to redeem an £8,000 high-interest gallery note and clashed bitterly with him upon refusal.",
    "伊芙琳盘算塞伦画廊五千金镑虚假壁画承兑汇票填平私人贴现银号高息押契":
        "Evelyn privately worries over covering her discount-house debt with a £5,000 forged mural promissory bill from Salem Gallery.",
    "伊芙琳在桥牌开局切牌瞬间瞥见索恩右袖口沾有弧形厚玻璃细屑且并无苦杏仁异味":
        "At the opening bridge cut, Evelyn noticed curved thick-glass slivers clinging to Thorne's right cuff with zero bitter-almond scent.",
    "伊芙琳误判克拉拉早在打牌前便知晓茶中有毒且全程沉默替索恩打掩护串供":
        "Evelyn misjudges that Clara already knew the tea was poisoned before bridge and kept silent to collude with Thorne.",
    "克拉拉清白无私罪但因五年前黑松矿井停工预警条遭截而背负愧疚并畏惧索恩威权":
        "Clara is innocent of private crimes but carries five years of guilt over Thomas's intercepted seepage warning and fears Thorne's authority.",
    "克拉拉平安夜次晨抄录温室记录发现铜盒气压计齿轮留有细铜丝逆拨划痕绝非寒潮冻裂":
        "Copying conservatory logs after Christmas Eve, Clara noticed bright wire scratches forced backward on the barograph gears—not frost damage.",
    "克拉拉送急件与矿难旧账时隔门听见亚瑟只抱怨索恩所端热茶苦得刺喉且走廊毫无苦杏仁味":
        "Delivering dispatches upstairs, Clara heard Arthur complain through the door only that Thorne's hot tea was throat-searingly bitter, with zero almond odor in the hall.",
    "克拉拉全程参与一楼桥牌局时全然不知晚茶有毒仅因惧怕索恩而低头沉默":
        "Throughout the parlor bridge game, Clara had no idea the tea was poisoned and stayed quiet solely out of fear of Thorne.",
    "奥利弗因灰石镇牌馆六百金镑赌债偷偷搬走庄园陈酿后门变卖还债":
        "Owing £600 at the Greystone card house, Oliver secretly hauled away vintage manor wine to sell out the back door.",
    "奥利弗隔暗间木屏风亲眼撞见家族律师马库斯密会北境矿业辛迪加代表收受二千金镑不记名本票":
        "Behind a tavern screen, Oliver witnessed family counsel Marcus accept a £2,000 bearer note from a Northern Mining Syndicate agent.",
    "奥利弗在厨房亲见索恩端走热镇静晚茶银托盘并顺手借走灶台边敲核桃壳用的黄铜小锤":
        "In the kitchen Oliver saw Thorne take the hot evening tea tray himself and borrow the small brass walnut hammer beside the hearth.",
    "奥利弗夜间私自搬走几箱准备拿去典当还赌债的庄园波尔多红酒":
        "At night Oliver secretly carried off cases of manor Bordeaux to pawn toward his gambling debts.",
    "奥利弗透过酒窖通风井清晰听见楼上书房重物倒地与碎杯脆响并核对随身怀表":
        "Through the cellar heating shaft Oliver clearly heard a heavy collapse and shattering cup upstairs and checked his pocket watch.",
    "奥利弗稍后在厨房烧铜壶热水并亲手送往西偏厅交给林登公证人从而具备清晰不在场证明":
        "Shortly afterward Oliver boiled a copper kettle and carried hot water to Notary Lyndon in the west parlor, giving himself a clear alibi.",
    "格蕾丝暗藏亲弟刻字第十三号黄铜矿灯牌并亲眼见证海伦娜暴毙夜索恩勒令销毁无臭苦乌头银药碗":
        "Grace guards her late brother's inscribed brass tag #13 and witnessed Thorne order her to dump Lady Helena's odorless aconite bowl.",
    "格蕾丝平安夜巡夜目击穿白大褂身影仓促离开档案偏厅且次晨温室铜盒气压计离奇停摆":
        "On Christmas Eve patrol Grace saw a white-coated figure hurry away from the archive wing before the conservatory barograph stopped dead.",
    "格蕾丝巡楼时在走廊药房拐角瞥见白大褂身影将深琥珀色空药瓶塞入通风百叶口":
        "On upstairs rounds Grace glimpsed a white coat stuffing a dark amber empty vial into the dispensary louver vent.",
    "格蕾丝潜入书房取矿难旧账目击亚瑟早已气绝冷茶带苦杏仁味且碎裂座钟已超前停摆因而暂退地下室观望":
        "Slipping into the study for mine ledgers, Grace found Arthur already cold, bitter-almond odor on the tea, and the clock already ahead at 22:30, then withdrew to watch.",
    # Runtime dynamic blocks
    "索恩后台以画廊财务把柄完成二次施压令伊芙琳愈发缄口唯有证明有人栽赃画箱方能令其反戈":
        "Thorne quietly pressured Evelyn again over her gallery bills; only proving someone tampered with her paint trunk will turn her.",
    "索恩从书房下楼借添酒私下拿财务软肋敲打伊芙琳稳住桥牌口径令其神色骤冷":
        "Thorne came downstairs under pretext of pouring brandy and quietly warned Evelyn with her financial leverage to hold the bridge story.",
    "索恩幕后提及塞伦画廊五千金镑虚假壁画承兑汇票底单威胁伊芙琳":
        "Thorne threatened Evelyn in private with the £5,000 forged Salem Gallery mural bill.",
    "索恩下楼赴一楼大厅借添白兰地暗中敲打伊芙琳稳住桥牌局不在场证明":
        "Thorne went down to the parlor to pour brandy and quietly intimidate Evelyn into maintaining the bridge alibi.",
    "克拉拉趁壁炉添柴悄悄耳语提醒伊芙琳书房晚茶有毒且自己打牌时并不知情":
        "While stoking the hearth, Clara whispered to warn Evelyn that the study tea was poisoned and swore she knew nothing during bridge.",
    "索恩在双凶清算后伏法认罪并咬死补刀者系马库斯":
        "After the dual-killer reckoning, Thorne confesses his share and insists Marcus delivered the cyanide coup de grâce.",
    "索恩在看押室坚持自己仅用无臭乌头并引导林登查验药房通风口空瓶与马库斯":
        "In detention Thorne insists he only used odorless aconite and points Lyndon toward the dispensary vent vial and Marcus.",
    "林登质询苦杏仁茶渍索恩闻言微怔半秒旋即冷驳并准备下楼敲打伊芙琳":
        "Questioned about bitter-almond tea, Thorne freezes for half a beat, dismisses it coldly, and moves to go downstairs and warn Evelyn.",
    "林登问及书房晚茶索恩神色镇定以寻常安神茶与炉火渐弱作答":
        "Asked about the evening tea, Thorne stays composed and blames a dying hearth for the cold spill.",
    "林登质疑座钟正面砸裂与指针划痕索恩冷言敷衍并下楼稳住伊芙琳":
        "Challenged on the smashed clock and spindle scratches, Thorne deflects coldly and heads downstairs to steady Evelyn.",
    "林登探问五年前黑松矿难旧账索恩以官方归档为由冷淡挡回":
        "Pressed about Black Pine five years ago, Thorne brushes it off behind official filings.",
    "索恩向林登重申座钟停摆时刻自己正在一楼打桥牌":
        "Thorne reiterates to Lyndon that he was playing bridge downstairs when the clock stopped.",
    "马库斯彻底崩溃供认借钟氰化补刀与五年前倒签法务包黑幕":
        "Marcus collapses and confesses to the borrowed-clock cyanide kill and the five-year-old backdated Trinity Bank legal bundle.",
    "马库斯在保密遮蔽生效后按约配合":
        "With the notary redaction seal executed, Marcus cooperates as agreed.",
    "马库斯得知林登已查出书房异状后提出愿献出楼上听证换取林登依法遮蔽其偏厅商业私事":
        "Learning Lyndon spotted anomalies in the study, Marcus offers his upstairs acoustic testimony in exchange for sealing his archive errand.",
    "马库斯口头谈判承认在档案偏厅替塞伦港客户取走私押胶卷与火漆印鉴":
        "During negotiation, Marcus admits retrieving escrow film negatives and a wax seal in the archive wing for a Salem Port client.",
    "马库斯向林登表态自己未入书房且与矿难旧账无私下纠葛并暗示等查清书房异状后再谈":
        "Marcus denies entering the study or having any mine stake, hinting they can talk further once Lyndon checks the study.",
    "马库斯在第二幕 L0 防线嗤笑索恩疯言并要求林登拿出第二凶手化学铁证":
        "On Act 2 L0 defense, Marcus scoffs at Thorne's outburst and demands hard chemical proof of a second killer.",
    "马库斯退守 L1 防线毒辣甩锅伊芙琳称看见其下楼并嫁祸画廊氰化钾":
        "Retreating to L1 defense, Marcus frames Evelyn, claiming he saw her come downstairs and blaming her gallery cyanide.",
    "马库斯陷入 L2 绝境死咬昨夜公证黑笔保密特权拒不松口":
        "Cornered at L2, Marcus clings to last night's Black-Pen confidentiality seal and refuses to budge.",
    "马库斯在 L2 绝境负隅顽抗等待林登红笔终局总攻":
        "Cornered at L2, Marcus stalls behind courtroom burden of proof awaiting Lyndon's final dossier.",
    "克拉拉面对遮蔽提议断然拒绝并重申自身清白无私罪":
        "Clara refuses redaction outright and reaffirms she has no private crime to hide.",
    "克拉拉得知茶中有毒后惊醒交出隔门听闻老爷只骂茶苦无杏仁味并准备暗中提醒伊芙琳":
        "Shocked to hear the tea was tampered with, Clara reveals Arthur complained only of bitter tea (no almond smell) and moves to warn Evelyn.",
    "克拉拉次晨向林登指出平安夜温室气压计齿轮逆拨划痕与昨夜座钟同源":
        "At dawn Clara points Lyndon to the Christmas Eve barograph gear scratches matching the rigged study clock.",
    "克拉拉因畏惧索恩暂未吐露茶苦细节，等待林登查明书房异状":
        "Fearing Thorne, Clara withholds the bitter-tea detail until Lyndon inspects the study.",
    "伊芙琳怒斥马库斯栽赃并强调桥牌记分纸与亡母海伦娜乌头旧案":
        "Evelyn denounces Marcus's frame-up, citing the bridge score sheet and her late mother's aconite case.",
    "伊芙琳重申切牌时仅见索恩袖口玻璃屑且无苦杏仁异味":
        "Evelyn reiterates seeing thick-glass dust on Thorne's cuff at the cut with zero almond scent.",
    "因索恩已完成后台二次施压伊芙琳拒不松口并暗示林登先查衣帽间画箱":
        "Under Thorne's renewed quiet pressure, Evelyn refuses to open up until Lyndon checks her cloakroom paint trunk.",
    "伊芙琳厘清双时态时间差推翻对克拉拉的旧误判并作证索恩袖口仅沾弧形玻璃细屑且毫无杏仁味":
        "Clarifying the bitemporal gap, Evelyn overturns her prior misjudgment of Clara and testifies Thorne's cuff held curved glass dust with zero almond scent.",
    "伊芙琳厘清双时态时间差推翻对克拉拉旧误判并作证索恩右袖口仅沾玻璃屑无杏仁味":
        "Clarifying the bitemporal gap, Evelyn overturns her prior misjudgment of Clara and testifies Thorne's right cuff held glass dust with zero almond scent.",
    "伊芙琳承认傍晚争吵与画箱药剂但仍深陷对克拉拉串供的双时态误判":
        "Evelyn admits the evening quarrel and gallery chemicals yet remains trapped in her bitemporal misjudgment of Clara.",
    "奥利弗受凌晨马库斯威逼收买影响在林登面前强装失忆否认酒馆见闻":
        "Coerced by Marcus at 03:15, Oliver feigns amnesia before Lyndon and denies the tavern sighting.",
    "奥利弗在 Track A 清晨苏醒后向林登描述凌晨袭击者穿牛津皮鞋往温室方向离去":
        "Recovering at dawn, Oliver tells Lyndon his 03:15 attacker wore Salem Oxford shoes and headed toward the conservatory.",
    "奥利弗供出索恩厨房端热茶借走黄铜小锤并提醒林登自己稍后曾送铜壶热水":
        "Oliver reveals Thorne took the hot tea and borrowed the brass hammer, and notes his own hot-water delivery to Lyndon.",
    "奥利弗确认酒窖回风井听证并揭发马库斯在老橡木酒馆收受辛迪加二千金镑本票":
        "Oliver confirms the cellar shaft testimony and reveals Marcus taking a £2,000 Syndicate note at the Old Oak Tavern.",
    "奥利弗暗示掌握酒窖听证确切钟点但哀求林登依法遮蔽其私事才肯落字":
        "Oliver hints he knows the exact upstairs timestamp through the vent but begs Lyndon to seal his private cellar blunder first.",
    "奥利弗口头谈判承认欠赌债并在酒窖私自搬走波尔多红酒抵债":
        "During negotiation, Oliver admits gambling debts and secretly taking manor Bordeaux to cover them.",
    "格蕾丝松口揭露五年前海伦娜无臭苦乌头药渣及昨夜白大褂藏空瓶入药房通风口":
        "Grace opens up about Helena's odorless aconite dregs five years ago and the white coat hiding a vial in the dispensary vent.",
    "格蕾丝因五年前沃德旧案敌视陌生公证人暂不吐露铁证":
        "Bitter over Ward's signature five years ago, Grace distrusts the visiting notary and withholds her evidence.",
    "格蕾丝彻底信任林登并交出超前停钟目击与五年前索恩马库斯倒签共谋铁证":
        "Grace trusts Lyndon fully and hands over the ahead-of-time clock sighting plus the five-year-old Thorne–Marcus conspiracy.",
    "格蕾丝引导林登恭敬查验洗衣房煤箱暗龛与药房通风口空瓶":
        "Grace directs Lyndon to inspect the dispensary vent vial and the laundry alcove relic with respect.",
    "格蕾丝已交付矿难与22:15书房目击并提醒林登理清第一夜卷宗":
        "Having shared the mine ledgers and 22:15 study sighting, Grace urges Lyndon to organize his Night 1 dossier.",
    "格蕾丝已交付矿难与特定时刻书房目击并提醒林登理清第一夜卷宗":
        "Having shared the mine ledgers and study clock sighting, Grace urges Lyndon to organize his Night 1 dossier.",
    "格蕾丝坚定站在林登一边催促彻查双共犯":
        "Standing firmly beside Lyndon, Grace presses him to bring down both conspirators.",
    "索恩凌晨在看押室惊觉杯中苦杏仁白粉绝非无臭乌头碱遂隔门嘶吼必有第二凶手借钟补刀":
        "At 03:15 in detention, Thorne realizes the bitter-almond powder cannot be his odorless aconite and roars that a second killer struck under his rigged clock.",
    "马库斯凌晨击晕奥利弗并在温室焚毁暗盒且恃公证黑笔封条自以为高枕无忧":
        "At 03:15 Marcus knocked out Oliver, burned the film canister in the conservatory stove, and relied on Lyndon's Black-Pen seal as immunity.",
    "奥利弗凌晨遭马库斯以赌债与三百金镑威逼收买决定次晨装作失忆否认见过马库斯收受辛迪加本票":
        "At 03:15 Marcus coerced Oliver with £300 and his gambling debts into feigning amnesia at dawn about the tavern Syndicate note.",
    # Morning epiphanies stored in shards (both raw & MR-Mem contract-normalized forms)
    "一夜辗转反侧后猛然惊醒：昨夜书房强拨座钟与平安夜温室铜盒气压计齿轮细铜丝逆拨划痕如出一辙，且 21:40 书房热茶只苦无杏仁味！":
        NIGHT_EPIPHANIES_EN["clara"],
    "一夜辗转反侧后猛然惊醒：昨夜书房强拨座钟与平安夜温室铜盒气压计齿轮细铜丝逆拨划痕如出一辙，且 特定时刻 书房热茶只苦无杏仁味！":
        NIGHT_EPIPHANIES_EN["clara"],
    "次晨彻悟：五年前海伦娜无臭苦乌头药渣、平安夜白大褂现身、昨夜 21:49 通风口空药瓶与 22:15 超前停钟，索恩只用无臭乌头，冷茶杏仁味另有补刀黑手！":
        NIGHT_EPIPHANIES_EN["grace"],
    "次晨彻悟：五年前海伦娜无臭苦乌头药渣、平安夜白大褂现身、昨夜 特定时刻 通风口空药瓶与 特定时刻 超前停钟，索恩只用无臭乌头，冷茶杏仁味另有补刀黑手！":
        NIGHT_EPIPHANIES_EN["grace"],
    "次晨惊醒：亡母海伦娜生前同样抱怨索恩的乌头安神酊苦得刺喉；既已查明索恩不用苦杏仁，那偷我画廊氰化钾的补刀真凶就藏在牌桌三人之外！":
        NIGHT_EPIPHANIES_EN["evelyn"],
}


def translate_xray_block_en(sb: dict[str, Any]) -> dict[str, Any]:
    """Return an English-localized copy of a serialized MR-Mem block for X-Ray view."""
    out = dict(sb)
    out["facets"] = [FACET_EN.get(f, f) for f in (sb.get("facets") or [])]
    raw = str(sb.get("text") or "")

    if raw.startswith("[REDACTED]（已依法涂黑永久擦除"):
        out["text"] = "[REDACTED] (Permanently erased under notary seal; irreversible even under historical as_of)"
        return out

    prefix = ""
    body = raw
    m_sup = re.match(r"^\[历史旧看法 · 已被 ([^\]]+) 修正\]\s*(.*)$", raw)
    if m_sup:
        prefix = f"[Prior Belief · Superseded by {m_sup.group(1)}] "
        body = m_sup.group(2)

    if body in XRAY_BLOCK_TEXT_EN:
        out["text"] = prefix + XRAY_BLOCK_TEXT_EN[body]
        return out

    # Pattern translations for dynamic governance blocks
    m_seal = re.match(r"^([a-z]+)签下封口契约：\[REDACTED\]", body)
    if m_seal:
        aid = m_seal.group(1)
        aname = ACTORS_META_EN.get(aid, {}).get("name", aid)
        out["text"] = prefix + f"{aname} signed a redaction seal: [REDACTED] (private clause masked; key testimony retained)"
        return out

    m_press = re.match(r"^公证人以红笔命题矛盾对击穿(.+?)当前防线推进至(\w+)$", body)
    if m_press:
        out["text"] = prefix + f"Notary broke {translate_actor_name_zh(m_press.group(1))}'s defense layer with a Red-Pen Claim-Pair -> {m_press.group(2)}"
        return out

    m_final = re.match(r"^公证人以闭环红笔命题矛盾对彻底击穿(.+?)防线并登记双活矛盾$", body)
    if m_final:
        out["text"] = prefix + f"Notary shattered {translate_actor_name_zh(m_final.group(1))}'s defense via closed Red-Pen dossier (dual-active contradicts)"
        return out

    m_ask = re.match(r"^林登向(.+?)问询案情细节，对方保持戒备简短回应$", body)
    if m_ask:
        out["text"] = prefix + f"Lyndon questioned {translate_actor_name_zh(m_ask.group(1))}, who answered briefly on guard."
        return out

    out["text"] = prefix + body
    return out


_ZH_TO_EN_ACTOR = {
    "维克多·索恩": "Victor Thorne",
    "克拉拉·贝尔": "Clara Bell",
    "奥利弗·哈特": "Oliver Hart",
    "伊芙琳·灰石": "Evelyn Greystone",
    "格蕾丝·莫罗": "Grace Moreau",
    "马库斯·文斯": "Marcus Vance",
}


def translate_actor_name_zh(name: str) -> str:
    return _ZH_TO_EN_ACTOR.get(name, name)


def format_acquired_label_en(label_zh: str) -> str:
    if not label_zh:
        return "Night 1"
    out = label_zh
    for zh, en in (
        ("第一夜", "Night 1"),
        ("第二日", "Day 2"),
        ("第三日", "Day 3"),
        ("第四日", "Day 4"),
        ("第五日", "Day 5"),
        ("次日", "Day 2"),
    ):
        out = out.replace(zh, en)
    return out


def format_snapshot_meta_en(sw: dict[str, Any]) -> str:
    d = int(sw.get("day", 1) or 1)
    d_lbl = "Night 1" if d == 1 else f"Day {d}"
    t_hhmm = str(sw.get("clock_iso", ""))[11:16] or "23:15"
    tr_pct = round(float(sw.get("jury_trust", 0.64)) * 100)
    c_cnt = len(sw.get("notebook_claims") or [])
    return f"{d_lbl} {t_hhmm} (Trust {tr_pct}% · {c_cnt} clues)"
