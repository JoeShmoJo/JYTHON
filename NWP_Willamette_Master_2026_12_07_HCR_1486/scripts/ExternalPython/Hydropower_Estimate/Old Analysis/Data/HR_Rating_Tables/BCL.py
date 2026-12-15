# -*- coding: utf-8 -*-
"""
Created on Fri Jun  2 10:19:21 2023

Min_Gate_Opening_Check


@author: g2encjer
"""

import pandas as pd

one_spwy_gate = {
    'Elev': [1163,1164,1165,1166,1167,1168,1169,1170,1171,1172,1173,1174,1175,1176,1177,1178,1179,1180,1181,1182,1183,1184,1185,1186,1187,1188,1189,1190,1191,1192,1193,1194,1195,1196,1197,1198,1199,1200,1201,1202,1203,1204,1205,1206,1207,1208,1209,1210
],
    '1G_Min': [90,110,120,260,280,310,320,340,360,560,590,610,630,660,680,700,720,740,750,770,790,810,830,840,860,870,890,910,920,940,950,970,980,990,1010,1020,1040,1050,1060,1070,1090,1100,1110,1130,2280,4230,6610,8670
],
    '1G_Max': [280,600,960,1290,1650,2040,2470,2920,3260,3760,4280,4830,5400,6000,6620,7260,7920,8600,9310,10030,10780,11540,12330,13130,13960,14800,15660,16540,17430,17810,18180,19670,20060,21600,22000,23630,24040,25740,26170,27930,28370,30190,30650,32380,32850,34540,35020,36730
],
    'Free Flow': [280,600,990,1450,1960,2520,3120,3760,4440,5160,5920,6710,7530,8380,9260,10170,11110,12080,13070,14090,15130,16200,17290,18410,19550,20710,21890,23100,24320,25570,26840,28130,29430,30760,32110,33470,34860,36260,37680,39120,40580,42060,43550,45060,46590,48130,49690,51270
]
}

SPWY_Rating = pd.DataFrame(one_spwy_gate)

SPWY_Rating['2G_Min'] = SPWY_Rating['1G_Min'] * 2
SPWY_Rating['3G_Min'] = SPWY_Rating['1G_Min'] * 3

SPWY_Rating['2G_Max'] = SPWY_Rating['1G_Max'] * 2
SPWY_Rating['3G_Max'] = SPWY_Rating['1G_Max'] * 3



# Define the column headers for the new table
Min_Flow = [1000, 1200, 1500]


# Create an empty list to store the rows of the new table
rows = []

# Iterate over each elevation in the 'Elev' column
for index in SPWY_Rating.index:
    # Create an empty list to store the cells of the current row
    row = []
    
    # Iterate over each column header
    for min_flow in Min_Flow:
        # Check the conditions and assign the value accordingly
        if SPWY_Rating.loc[SPWY_Rating.index == index, '1G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '1G_Max'].values[0]:
            row.append(1)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '2G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '2G_Max'].values[0]:
            row.append(2)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '3G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '3G_Max'].values[0]:
            row.append(3)
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

SPWY_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
SPWY_Gates_Used['Elev'] = SPWY_Rating['Elev']




