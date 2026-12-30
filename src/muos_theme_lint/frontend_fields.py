"""Scheme field names and types from muOS frontend c56a9ebc2b15059dce59b65835b5b5768400b44e.

This is a runtime field inventory, not a JSON schema.
"""

FIELDS: dict[str, dict[str, str]] = {
    'animation': {
        **dict.fromkeys((
            'ANIMATION_DELAY', 'ANIMATION_REPEAT', 'ANIMATION_FOREGROUND', 'ANIMATION_POSITION',
            'ANIMATION_ALPHA',
        ), 'int'),
    },
    'background': {
        **dict.fromkeys((
            'BACKGROUND_ALPHA', 'BACKGROUND_GRADIENT_START', 'BACKGROUND_GRADIENT_STOP',
            'BACKGROUND_GRADIENT_DIRECTION', 'BACKGROUND_GRADIENT_DITHER', 'BACKGROUND_GRADIENT_BLUR',
        ), 'int'),
        **dict.fromkeys((
            'BACKGROUND', 'BACKGROUND_GRADIENT_COLOR',
        ), 'hex'),
    },
    'bar': {
        **dict.fromkeys((
            'BAR_WIDTH', 'BAR_HEIGHT', 'BAR_BACKGROUND_ALPHA', 'BAR_BORDER_ALPHA', 'BAR_RADIUS',
            'BAR_PROGRESS_WIDTH', 'BAR_PROGRESS_HEIGHT', 'BAR_PROGRESS_BACKGROUND_ALPHA',
            'BAR_PROGRESS_ACTIVE_BACKGROUND_ALPHA', 'BAR_PROGRESS_RADIUS', 'BAR_ICON_ALPHA', 'BAR_Y_POS',
        ), 'int'),
        **dict.fromkeys((
            'BAR_BACKGROUND', 'BAR_BORDER', 'BAR_PROGRESS_BACKGROUND', 'BAR_PROGRESS_ACTIVE_BACKGROUND',
            'BAR_ICON',
        ), 'hex'),
    },
    'battery': {
        **dict.fromkeys((
            'BATTERY_NORMAL_ALPHA', 'BATTERY_ACTIVE_ALPHA', 'BATTERY_LOW_ALPHA', 'BATTERY_PERCENTAGE_ALPHA',
        ), 'int'),
        **dict.fromkeys((
            'BATTERY_NORMAL', 'BATTERY_ACTIVE', 'BATTERY_LOW',
        ), 'hex'),
    },
    'bluetooth': {
        **dict.fromkeys((
            'BLUETOOTH_NORMAL_ALPHA', 'BLUETOOTH_ACTIVE_ALPHA',
        ), 'int'),
        **dict.fromkeys((
            'BLUETOOTH_NORMAL', 'BLUETOOTH_ACTIVE',
        ), 'hex'),
    },
    'charging': {
        **dict.fromkeys((
            'CHARGER_BACKGROUND_ALPHA', 'CHARGER_TEXT_ALPHA', 'CHARGER_Y_POS',
        ), 'int'),
        **dict.fromkeys((
            'CHARGER_BACKGROUND', 'CHARGER_TEXT',
        ), 'hex'),
    },
    'counter': {
        **dict.fromkeys((
            'COUNTER_PADDING_AROUND', 'COUNTER_PADDING_SIDE', 'COUNTER_PADDING_TOP', 'COUNTER_BORDER_ALPHA',
            'COUNTER_BORDER_WIDTH', 'COUNTER_RADIUS', 'COUNTER_BACKGROUND_ALPHA', 'COUNTER_TEXT_ALPHA',
            'COUNTER_TEXT_FADE_TIME',
        ), 'int'),
        **dict.fromkeys((
            'COUNTER_ALIGNMENT',
        ), 'uint'),
        **dict.fromkeys((
            'COUNTER_BORDER_COLOUR', 'COUNTER_BACKGROUND', 'COUNTER_TEXT',
        ), 'hex'),
        **dict.fromkeys((
            'COUNTER_TEXT_SEPARATOR',
        ), 'str'),
    },
    'date': {
        **dict.fromkeys((
            'DATETIME_ALPHA', 'DATETIME_ALIGN', 'PADDING_LEFT', 'PADDING_RIGHT', 'DATETIME_STATUS_POSITION',
        ), 'int'),
        **dict.fromkeys((
            'DATETIME_TEXT',
        ), 'hex'),
    },
    'dialogue': {
        **dict.fromkeys((
            'DIALOGUE_BACKGROUND_ALPHA', 'DIALOGUE_BORDER_ALPHA', 'DIALOGUE_DIM_ALPHA',
            'DIALOGUE_SELECTION_ALPHA', 'DIALOGUE_RADIUS_MAIN', 'DIALOGUE_RADIUS_SELECTED',
            'DIALOGUE_SHADOW_ALPHA', 'DIALOGUE_SHADOW_X_OFFSET', 'DIALOGUE_SHADOW_Y_OFFSET',
            'DIALOGUE_SHADOW_ALPHA_FOCUS', 'DIALOGUE_SHADOW_X_OFFSET_FOCUS', 'DIALOGUE_SHADOW_Y_OFFSET_FOCUS',
        ), 'int'),
        **dict.fromkeys((
            'DIALOGUE_BACKGROUND', 'DIALOGUE_BORDER', 'DIALOGUE_TITLE', 'DIALOGUE_CONTENT', 'DIALOGUE_OPTION',
            'DIALOGUE_SELECTION', 'DIALOGUE_SHADOW_COLOUR', 'DIALOGUE_SHADOW_COLOUR_FOCUS',
        ), 'hex'),
    },
    'font': {
        **dict.fromkeys((
            'FONT_LIST_SIZE', 'FONT_HEADER_SIZE', 'FONT_FOOTER_SIZE', 'FONT_PANEL_SIZE', 'FONT_HEADER_PAD_TOP',
            'FONT_HEADER_PAD_BOTTOM', 'FONT_HEADER_ICON_PAD_TOP', 'FONT_HEADER_ICON_PAD_BOTTOM',
            'FONT_FOOTER_PAD_TOP', 'FONT_FOOTER_PAD_BOTTOM', 'FONT_FOOTER_ICON_PAD_TOP',
            'FONT_FOOTER_ICON_PAD_BOTTOM', 'FONT_MESSAGE_PAD_TOP', 'FONT_MESSAGE_PAD_BOTTOM',
            'FONT_MESSAGE_ICON_PAD_TOP', 'FONT_MESSAGE_ICON_PAD_BOTTOM', 'FONT_LIST_PAD_TOP',
            'FONT_LIST_PAD_BOTTOM', 'FONT_LIST_PAD_LEFT', 'FONT_LIST_PAD_RIGHT', 'FONT_LIST_ICON_PAD_TOP',
            'FONT_LIST_ICON_PAD_BOTTOM',
        ), 'int'),
    },
    'footer': {
        **dict.fromkeys((
            'FOOTER_HEIGHT', 'FOOTER_TEXT_ALPHA',
        ), 'int'),
        **dict.fromkeys((
            'FOOTER_BACKGROUND_ALPHA',
        ), 'uint'),
        **dict.fromkeys((
            'FOOTER_BACKGROUND', 'FOOTER_TEXT',
        ), 'hex'),
    },
    'glyph': {
        **dict.fromkeys((
            'LIST', 'FOOTER', 'HEADER', 'GRID',
        ), 'int'),
    },
    'grid': {
        **dict.fromkeys((
            'NAVIGATION_TYPE', 'BACKGROUND_ALPHA', 'ALIGNMENT', 'ALIGNMENT_X_OFFSET', 'ALIGNMENT_Y_OFFSET',
            'LOCATION_X', 'LOCATION_Y', 'COLUMN_COUNT', 'COLUMN_PADDING', 'ROW_COUNT', 'CAROUSEL_FADE',
            'LAYOUT_SLOT_GAP', 'CELL_ANIMATION_TIME', 'ROW_PADDING', 'CURRENT_ITEM_LABEL_ALIGNMENT',
            'CURRENT_ITEM_LABEL_WIDTH', 'CURRENT_ITEM_LABEL_HEIGHT', 'CURRENT_ITEM_LABEL_OFFSET_X',
            'CURRENT_ITEM_LABEL_OFFSET_Y', 'CURRENT_ITEM_LABEL_RADIUS', 'CURRENT_ITEM_LABEL_BORDER_WIDTH',
            'CURRENT_ITEM_LABEL_BORDER_ALPHA', 'CURRENT_ITEM_LABEL_BACKGROUND_ALPHA',
            'CURRENT_ITEM_LABEL_BACKGROUND_GRADIENT_START', 'CURRENT_ITEM_LABEL_BACKGROUND_GRADIENT_STOP',
            'CURRENT_ITEM_LABEL_BACKGROUND_GRADIENT_DIRECTION', 'CURRENT_ITEM_LABEL_SHADOW_WIDTH',
            'CURRENT_ITEM_LABEL_SHADOW_X_OFFSET', 'CURRENT_ITEM_LABEL_SHADOW_Y_OFFSET',
            'CURRENT_ITEM_LABEL_LABEL_LONG_MODE', 'CURRENT_ITEM_LABEL_TEXT_ALPHA',
            'CURRENT_ITEM_LABEL_TEXT_ALIGNMENT', 'CURRENT_ITEM_LABEL_TEXT_LINE_SPACING',
            'CURRENT_ITEM_LABEL_TEXT_PADDING_BOTTOM', 'CURRENT_ITEM_LABEL_TEXT_PADDING_LEFT',
            'CURRENT_ITEM_LABEL_TEXT_PADDING_RIGHT', 'CURRENT_ITEM_LABEL_TEXT_PADDING_TOP', 'ROW_HEIGHT',
            'COLUMN_WIDTH', 'CELL_COLUMN_ALIGN', 'CELL_ROW_ALIGN', 'CELL_WIDTH', 'CELL_HEIGHT', 'CELL_RADIUS',
            'CELL_CLIP_CORNER', 'CELL_BORDER_WIDTH', 'CELL_IMAGE_PADDING_TOP', 'CELL_TEXT_PADDING_BOTTOM',
            'CELL_TEXT_PADDING_SIDE', 'CELL_TEXT_LINE_SPACING', 'CELL_LABEL_LONG_MODE', 'CELL_SHADOW_WIDTH',
            'CELL_SHADOW_X_OFFSET', 'CELL_SHADOW_Y_OFFSET', 'CELL_DEFAULT_BACKGROUND_ALPHA',
            'CELL_DEFAULT_BACKGROUND_GRADIENT_START', 'CELL_DEFAULT_BACKGROUND_GRADIENT_STOP',
            'CELL_DEFAULT_BACKGROUND_GRADIENT_DIRECTION', 'CELL_DEFAULT_BORDER_ALPHA',
            'CELL_DEFAULT_IMAGE_ALPHA', 'CELL_DEFAULT_IMAGE_RECOLOUR_ALPHA', 'CELL_DEFAULT_TEXT_ALPHA',
            'CELL_FOCUS_BACKGROUND_ALPHA', 'CELL_FOCUS_BACKGROUND_GRADIENT_START',
            'CELL_FOCUS_BACKGROUND_GRADIENT_STOP', 'CELL_FOCUS_BACKGROUND_GRADIENT_DIRECTION',
            'CELL_FOCUS_BORDER_ALPHA', 'CELL_FOCUS_IMAGE_ALPHA', 'CELL_FOCUS_IMAGE_RECOLOUR_ALPHA',
            'CELL_FOCUS_TEXT_ALPHA', 'CELL_FOCUS_GLOW_WIDTH', 'CELL_FOCUS_GLOW_PULSE',
        ), 'int'),
        **dict.fromkeys((
            'BACKGROUND', 'CURRENT_ITEM_LABEL_BORDER', 'CURRENT_ITEM_LABEL_BACKGROUND',
            'CURRENT_ITEM_LABEL_BACKGROUND_GRADIENT_COLOR', 'CURRENT_ITEM_LABEL_SHADOW',
            'CURRENT_ITEM_LABEL_TEXT', 'CELL_SHADOW', 'CELL_DEFAULT_BACKGROUND',
            'CELL_DEFAULT_BACKGROUND_GRADIENT_COLOR', 'CELL_DEFAULT_BORDER', 'CELL_DEFAULT_IMAGE_RECOLOUR',
            'CELL_DEFAULT_TEXT', 'CELL_FOCUS_BACKGROUND', 'CELL_FOCUS_BACKGROUND_GRADIENT_COLOR',
            'CELL_FOCUS_BORDER', 'CELL_FOCUS_IMAGE_RECOLOUR', 'CELL_FOCUS_TEXT', 'CELL_FOCUS_GLOW',
        ), 'hex'),
    },
    'header': {
        **dict.fromkeys((
            'HEADER_HEIGHT', 'HEADER_TEXT_ALPHA', 'HEADER_TEXT_ALIGN', 'PADDING_LEFT', 'PADDING_RIGHT',
        ), 'int'),
        **dict.fromkeys((
            'HEADER_BACKGROUND_ALPHA',
        ), 'uint'),
        **dict.fromkeys((
            'HEADER_BACKGROUND', 'HEADER_TEXT',
        ), 'hex'),
    },
    'help': {
        **dict.fromkeys((
            'HELP_BACKGROUND_ALPHA', 'HELP_BORDER_ALPHA', 'HELP_RADIUS',
        ), 'int'),
        **dict.fromkeys((
            'HELP_BACKGROUND', 'HELP_BORDER', 'HELP_CONTENT', 'HELP_TITLE',
        ), 'hex'),
    },
    'image_list': {
        **dict.fromkeys((
            'IMAGE_LIST_ALPHA', 'IMAGE_LIST_RADIUS', 'IMAGE_LIST_RECOLOUR_ALPHA', 'IMAGE_LIST_PAD_TOP',
            'IMAGE_LIST_PAD_BOTTOM', 'IMAGE_LIST_PAD_LEFT', 'IMAGE_LIST_PAD_RIGHT', 'IMAGE_PREVIEW_ALPHA',
            'IMAGE_PREVIEW_RADIUS', 'IMAGE_PREVIEW_RECOLOUR_ALPHA',
        ), 'int'),
        **dict.fromkeys((
            'IMAGE_LIST_RECOLOUR', 'IMAGE_PREVIEW_RECOLOUR',
        ), 'hex'),
    },
    'keyboard': {
        **dict.fromkeys((
            'OSK_BACKGROUND_ALPHA', 'OSK_BORDER_ALPHA', 'OSK_RADIUS', 'OSK_TEXT_ALPHA', 'OSK_TEXT_FOCUS_ALPHA',
            'OSK_ITEM_BACKGROUND_ALPHA', 'OSK_ITEM_BACKGROUND_FOCUS_ALPHA', 'OSK_ITEM_BORDER_ALPHA',
            'OSK_ITEM_BORDER_FOCUS_ALPHA', 'OSK_ITEM_RADIUS', 'OSK_ITEM_SHADOW_ALPHA',
            'OSK_ITEM_SHADOW_X_OFFSET', 'OSK_ITEM_SHADOW_Y_OFFSET', 'OSK_ITEM_SHADOW_ALPHA_FOCUS',
            'OSK_ITEM_SHADOW_X_OFFSET_FOCUS', 'OSK_ITEM_SHADOW_Y_OFFSET_FOCUS',
        ), 'int'),
        **dict.fromkeys((
            'OSK_BACKGROUND', 'OSK_BORDER', 'OSK_TEXT', 'OSK_TEXT_FOCUS', 'OSK_ITEM_BACKGROUND',
            'OSK_ITEM_BACKGROUND_FOCUS', 'OSK_ITEM_BORDER', 'OSK_ITEM_BORDER_FOCUS', 'OSK_ITEM_SHADOW_COLOUR',
            'OSK_ITEM_SHADOW_COLOUR_FOCUS',
        ), 'hex'),
    },
    'list': {
        **dict.fromkeys((
            'LIST_DEFAULT_RADIUS', 'LIST_ROTATE_X', 'LIST_ROTATE_Y', 'LIST_PERSPECTIVE', 'LIST_FADE',
            'LIST_DEFAULT_BACKGROUND_ALPHA', 'LIST_DEFAULT_GRADIENT_START', 'LIST_DEFAULT_GRADIENT_STOP',
            'LIST_DEFAULT_GRADIENT_DIRECTION', 'LIST_DEFAULT_BORDER_WIDTH', 'LIST_DEFAULT_BORDER_SIDE',
            'LIST_DEFAULT_INDICATOR_ALPHA', 'LIST_DEFAULT_TEXT_ALPHA', 'LIST_DEFAULT_GLYPH_PAD_LEFT',
            'LIST_DEFAULT_GLYPH_PAD_RIGHT', 'LIST_DEFAULT_GLYPH_ALPHA', 'LIST_DEFAULT_GLYPH_RECOLOUR_ALPHA',
            'LIST_DEFAULT_LABEL_LONG_MODE', 'LIST_DEFAULT_SHADOW_ALPHA', 'LIST_DEFAULT_SHADOW_X_OFFSET',
            'LIST_DEFAULT_SHADOW_Y_OFFSET', 'LIST_DISABLED_TEXT_ALPHA', 'LIST_FOCUS_BACKGROUND_ALPHA',
            'LIST_FOCUS_GRADIENT_START', 'LIST_FOCUS_GRADIENT_STOP', 'LIST_FOCUS_GRADIENT_DIRECTION',
            'LIST_FOCUS_BORDER_WIDTH', 'LIST_FOCUS_BORDER_SIDE', 'LIST_FOCUS_INDICATOR_ALPHA',
            'LIST_FOCUS_TEXT_ALPHA', 'LIST_FOCUS_GLYPH_ALPHA', 'LIST_FOCUS_GLYPH_RECOLOUR_ALPHA',
            'LIST_FOCUS_SHADOW_ALPHA', 'LIST_FOCUS_SHADOW_X_OFFSET', 'LIST_FOCUS_SHADOW_Y_OFFSET',
        ), 'int'),
        **dict.fromkeys((
            'LIST_DEFAULT_BACKGROUND', 'LIST_DEFAULT_INDICATOR', 'LIST_DEFAULT_TEXT',
            'LIST_DEFAULT_GLYPH_RECOLOUR', 'LIST_DEFAULT_SHADOW_COLOUR', 'LIST_DISABLED_TEXT',
            'LIST_FOCUS_BACKGROUND', 'LIST_FOCUS_INDICATOR', 'LIST_FOCUS_TEXT', 'LIST_FOCUS_GLYPH_RECOLOUR',
            'LIST_FOCUS_SHADOW_COLOUR',
        ), 'hex'),
    },
    'misc': {
        **dict.fromkeys((
            'STATIC_ALIGNMENT', 'CONTENT_ITEM_COUNT', 'CONTENT_ITEM_HEIGHT', 'CONTENT_ITEM_SPACING',
            'CONTENT_SIZE_TO_CONTENT', 'CONTENT_ALIGNMENT', 'CONTENT_PADDING_LEFT', 'CONTENT_PADDING_TOP',
            'CONTENT_HEIGHT', 'CONTENT_WIDTH', 'ANIMATED_BACKGROUND', 'RANDOM_BACKGROUND', 'IMAGE_OVERLAY',
            'NAVIGATION_TYPE', 'MENU_STYLE', 'ANTIALIASING', 'LABEL_WIDTH', 'PEEK_OPACITY',
        ), 'int'),
        **dict.fromkeys((
            'MENU_STYLE_NAME',
        ), 'str'),
    },
    'navigation': {
        **dict.fromkeys((
            'NAV_LR_GLYPH_ALPHA', 'NAV_LR_GLYPH_RECOLOUR_ALPHA', 'NAV_LR_TEXT_ALPHA', 'NAV_UD_GLYPH_ALPHA',
            'NAV_UD_GLYPH_RECOLOUR_ALPHA', 'NAV_UD_TEXT_ALPHA', 'NAV_A_GLYPH_ALPHA',
            'NAV_A_GLYPH_RECOLOUR_ALPHA', 'NAV_A_TEXT_ALPHA', 'NAV_B_GLYPH_ALPHA',
            'NAV_B_GLYPH_RECOLOUR_ALPHA', 'NAV_B_TEXT_ALPHA', 'NAV_C_GLYPH_ALPHA',
            'NAV_C_GLYPH_RECOLOUR_ALPHA', 'NAV_C_TEXT_ALPHA', 'NAV_X_GLYPH_ALPHA',
            'NAV_X_GLYPH_RECOLOUR_ALPHA', 'NAV_X_TEXT_ALPHA', 'NAV_Y_GLYPH_ALPHA',
            'NAV_Y_GLYPH_RECOLOUR_ALPHA', 'NAV_Y_TEXT_ALPHA', 'NAV_Z_GLYPH_ALPHA',
            'NAV_Z_GLYPH_RECOLOUR_ALPHA', 'NAV_Z_TEXT_ALPHA', 'NAV_MENU_GLYPH_ALPHA',
            'NAV_MENU_GLYPH_RECOLOUR_ALPHA', 'NAV_MENU_TEXT_ALPHA',
        ), 'int'),
        **dict.fromkeys((
            'ALIGNMENT', 'SPACING',
        ), 'uint'),
        **dict.fromkeys((
            'NAV_LR_GLYPH', 'NAV_LR_TEXT', 'NAV_UD_GLYPH', 'NAV_UD_TEXT', 'NAV_A_GLYPH', 'NAV_A_TEXT',
            'NAV_B_GLYPH', 'NAV_B_TEXT', 'NAV_C_GLYPH', 'NAV_C_TEXT', 'NAV_X_GLYPH', 'NAV_X_TEXT',
            'NAV_Y_GLYPH', 'NAV_Y_TEXT', 'NAV_Z_GLYPH', 'NAV_Z_TEXT', 'NAV_MENU_GLYPH', 'NAV_MENU_TEXT',
        ), 'hex'),
    },
    'network': {
        **dict.fromkeys((
            'NETWORK_NORMAL_ALPHA', 'NETWORK_ACTIVE_ALPHA',
        ), 'int'),
        **dict.fromkeys((
            'NETWORK_NORMAL', 'NETWORK_ACTIVE',
        ), 'hex'),
    },
    'notification': {
        **dict.fromkeys((
            'MSG_BACKGROUND_ALPHA', 'MSG_BORDER_ALPHA', 'MSG_RADIUS', 'MSG_TEXT_ALPHA',
        ), 'int'),
        **dict.fromkeys((
            'MSG_BACKGROUND', 'MSG_BORDER', 'MSG_TEXT', 'MSG_LEVEL_SUCCESS', 'MSG_LEVEL_WARNING',
            'MSG_LEVEL_ERROR',
        ), 'hex'),
    },
    'roll': {
        **dict.fromkeys((
            'ROLL_TEXT_ALPHA', 'ROLL_BACKGROUND_ALPHA', 'ROLL_RADIUS', 'ROLL_SELECT_TEXT_ALPHA',
            'ROLL_SELECT_BACKGROUND_ALPHA', 'ROLL_SELECT_RADIUS', 'ROLL_BORDER_ALPHA', 'ROLL_BORDER_RADIUS',
        ), 'int'),
        **dict.fromkeys((
            'ROLL_TEXT', 'ROLL_BACKGROUND', 'ROLL_SELECT_TEXT', 'ROLL_SELECT_BACKGROUND', 'ROLL_BORDER_COLOUR',
        ), 'hex'),
    },
    'sdl': {
        **dict.fromkeys((
            'TEXTURE_BLEND_MODE', 'DRAW_BLEND_MODE', 'SOLID_R', 'SOLID_G', 'SOLID_B',
        ), 'int'),
        **dict.fromkeys((
            'RENDER_OFFSET_X', 'RENDER_OFFSET_Y',
        ), 'float'),
    },
    'status': {
        **dict.fromkeys((
            'ALIGN', 'PADDING_LEFT', 'PADDING_RIGHT',
        ), 'int'),
    },
    'terminal': {
        **dict.fromkeys((
            'FONT_SIZE', 'FOREGROUND', 'BACKGROUND',
        ), 'str'),
    },
    'verbose': {
        **dict.fromkeys((
            'VERBOSE_BOOT_BACKGROUND_ALPHA', 'VERBOSE_BOOT_TEXT_ALPHA', 'VERBOSE_BOOT_Y_POS',
        ), 'int'),
        **dict.fromkeys((
            'VERBOSE_BOOT_BACKGROUND', 'VERBOSE_BOOT_TEXT',
        ), 'hex'),
    },
}
