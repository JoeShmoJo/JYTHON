# -*- coding: utf-8 -*-
"""
Created on Fri Mar 10 08:19:42 2023

This script processed ResSim results to incorperate partial day 'spill' operations and produce new outlet daily averages and power estiamtes. The spill operations accomidated by this spreadsheet are alternative sequential outlet release priorities. The Willamette ResSim watershed is setup to prioritize the Penstock, then RO, then Spillway as a default. Spill release allocations are either Spillway, Penstock, RO or RO, Penstock,Spillway. 

@author: g2encjer


"""

abcde


import time
import os
import pandas as pd
import datetime
import numpy as np
import matplotlib.pyplot as plt
from pydsstools.heclib.dss import HecDss
from pydsstools.core import TimeSeriesContainer
from joblib import Parallel, delayed

start = time.time()
## Read in the CONFIG file
CONFIG_FILE = "../Config/NEW_NTOM_BIOP_02APR2025_CONFIG.xlsx" 

CONFIG = pd.read_excel(CONFIG_FILE, sheet_name="Config", header = 5)

# Format dates with generic leap year (1904)
CONFIG['Start'] = CONFIG['Start'].apply(lambda x: x.replace(year=1904))
CONFIG['End'] = CONFIG['End'].apply(lambda x: x.replace(year=1904))

# Simulation Path and F_Part for DSS read and naming of output folder
DSS = r"{}".format(CONFIG.Simulation_File_Path.iloc[0])
all_F_Parts = [
    #'DISP23_MGO0', 
    #'NO_PP_MGO-0',
     'NTOMOCT24-0'
    ]
# CONFIG.F_Part.iloc[0]

# Start and end date (shorten for debugging) will run if bigger period than data is available for but will take longer to extract.

startDate = "30sep1928 24:00:00"
endDate = "30sep2019 24:00:00"



#for F_Part in all_F_Parts:

def Spill_Processing(F_Part):

    # F_Part = 'NTOM31MAR-0'# For DEBUGGING

    # Read the sation service box on the CONFIG file. If Station Service  is True, Station service flows will be defined during the spill portion of the day. If False, no penstock use during spill operations. 
    
    Station_Service_During_Spill = bool(CONFIG.Station_Service_During_Spill.iloc[0])
    
    # If the alternative simulation data has already been exported to a pickle file the data will be imported from the pickle and not the DSS file (Much faster - Great for if only changing flow allocation)
    Have_Pickle = bool(CONFIG.Read_From_Pickle.iloc[0])
    
    # Create a folder in the OUT folder that will hold results (plots and tables). The folder is named using the F_Part and when the time the script was run.
    
    now = datetime.datetime.now()
    formatted_date = now.strftime("%d%b%Y_%H%M%S")
    folder_path = "../OUT/" + F_Part + '_' + formatted_date

    # Create the directory tree if it doesn't exist
    os.makedirs(folder_path, exist_ok=True)

    print(f"Folder created at: {folder_path}")
    
    # Define time-series needed for each reservoir.
    Reservoirs = {
        'BCL': {'Outflow':'//BIG CLIFF-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//BIG CLIFF-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//BIG CLIFF-POOL/ELEV//1DAY/' + F_Part + '/',
                'PP':'//BIG CLIFF-POWER PLANT/FLOW//1DAY/' + F_Part + '/',
                'PP_Max':'//BIG CLIFF-POWER PLANT/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'POW_Cap':'//BIG CLIFF-POWER PLANT/POWER-CAPACITY//1DAY/' + F_Part + '/',
                'PP_P':'//BIG CLIFF-POWER PLANT/POWER//1DAY/' + F_Part + '/',
                'SPWY':'//BIG CLIFF-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'TW':'//BIG CLIFF-POWER PLANT/ELEV-TAILWATER//1DAY/' + F_Part + '/',
                'Con':'//BIG CLIFF-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//BIG CLIFF_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'BLU': {'Outflow':'//BLUE RIVER-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//BLUE RIVER-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//BLUE RIVER-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//BLUE RIVER-REGULATING OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//BLUE RIVER-REGULATING OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'SPWY':'//BLUE RIVER-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'Con':'//BLUE RIVER-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//BLUE RIVER_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'COT': {'Outflow':'//COTTAGE GROVE-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//COTTAGE GROVE-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//COTTAGE GROVE-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//COTTAGE GROVE-REGULATED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//COTTAGE GROVE-REGULATED OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'SPWY':'//COTTAGE GROVE-UNCONTROLLED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'Con':'//COTTAGE GROVE-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//COTTAGE GROVE_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'CGR': {'Outflow':'//COUGAR-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//COUGAR-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//COUGAR-POOL/ELEV//1DAY/' + F_Part + '/',
                'DT':'//COUGAR-DIVERSION TUNNEL/FLOW//1DAY/' + F_Part + '/',
                'DT_Max':'//COUGAR-DIVERSION TUNNEL/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'RO':'//COUGAR-REGULATING OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//COUGAR-REGULATING OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'PP':'//COUGAR-POWER PLANT/FLOW//1DAY/' + F_Part + '/',
                'PP_Max':'//COUGAR-POWER PLANT/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'POW_Cap':'//COUGAR-POWER PLANT/POWER-CAPACITY//1DAY/' + F_Part + '/',
                'PP_P':'//COUGAR-POWER PLANT/POWER//1DAY/' + F_Part + '/',
                'TW':'//COUGAR-POWER PLANT/ELEV-TAILWATER//1DAY/' + F_Part + '/',
                'Con':'//COUGAR-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//COUGAR_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'DET': {'Outflow':'//DETROIT-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//DETROIT-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//DETROIT-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//DETROIT-UPPER CONTROLLED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//DETROIT-UPPER CONTROLLED OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'PP':'//DETROIT-POWER PLANT/FLOW//1DAY/' + F_Part + '/',
                'PP_Max':'//DETROIT-POWER PLANT/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'POW_Cap':'//DETROIT-POWER PLANT/POWER-CApacity//1DAY/' + F_Part + '/',
                'PP_P':'//DETROIT-POWER PLANT/POWER//1DAY/' + F_Part + '/',
                'SPWY':'//DETROIT-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'TW':'//DETROIT-POWER PLANT/ELEV-TAILWATER//1DAY/' + F_Part + '/',
                'Con':'//DETROIT-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//DETROIT_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'DEX': {'Outflow':'//DEXTER-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//DEXTER-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//DEXTER-POOL/ELEV//1DAY/' + F_Part + '/',
                'PP':'//DEXTER-POWER PLANT/FLOW//1DAY/' + F_Part + '/',
                'PP_Max':'//DEXTER-POWER PLANT/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'POW_Cap':'//DEXTER-POWER PLANT/POWER-CAPACITY//1DAY/' + F_Part + '/',
                'PP_P':'//DEXTER-POWER PLANT/POWER//1DAY/' + F_Part + '/',
                'TW':'//DEXTER-POWER PLANT/ELEV-TAILWATER//1DAY/' + F_Part + '/',
                'SPWY':'//DEXTER-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'Con':'//DEXTER-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//DEXTER_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                              },
        'DOR': {'Outflow':'//DORENA-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//DORENA-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//DORENA-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//DORENA-REGULATED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//DORENA-REGULATED OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'SPWY':'//DORENA-UNCONTROLLED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'Con':'//DORENA-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//DORENA_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'FAL': {'Outflow':'//FALL CREEK-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//FALL CREEK-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//FALL CREEK-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//FALL CREEK-REGULATED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//FALL CREEK-REGULATED OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'SPWY':'//FALL CREEK-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'Con':'//FALL CREEK-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//FALL CREEK_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'FRN': {'Outflow':'//FERN RIDGE-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//FERN RIDGE-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//FERN RIDGE-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//FERN RIDGE-REGULATED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//FERN RIDGE-REGULATED OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'SPWY':'//FERN RIDGE-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'Con':'//FERN RIDGE-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//FERN RIDGE_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'FOS': {'Outflow':'//FOSTER-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//FOSTER-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//FOSTER-POOL/ELEV//1DAY/' + F_Part + '/',
                'PP':'//FOSTER-POWER PLANT/FLOW//1DAY/' + F_Part + '/',
                'PP_Max':'//FOSTER-POWER PLANT/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'POW_Cap':'//FOSTER-POWER PLANT/POWER-CAPACITY//1DAY/' + F_Part + '/',
                'PP_P':'//FOSTER-POWER PLANT/POWER//1DAY/' + F_Part + '/',
                'TW':'//FOSTER-POWER PLANT/ELEV-TAILWATER//1DAY/' + F_Part + '/',
                'SPWY':'//FOSTER-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'Con':'//FOSTER-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//FOSTER_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'GPR': {'Outflow':'//GREEN PETER-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//GREEN PETER-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//GREEN PETER-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//GREEN PETER-CONTROLLED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//GREEN PETER-CONTROLLED OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'PP':'//GREEN PETER-POWER PLANT/FLOW//1DAY/' + F_Part + '/',
                'PP_Max':'//GREEN PETER-POWER PLANT/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'POW_Cap':'//GREEN PETER-POWER PLANT/POWER-CAPACITY//1DAY/' + F_Part + '/',
                'PP_P':'//GREEN PETER-POWER PLANT/POWER//1DAY/' + F_Part + '/',
                'TW':'//GREEN PETER-POWER PLANT/ELEV-TAILWATER//1DAY/' + F_Part + '/',
                'SPWY':'//GREEN PETER-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'Con':'//GREEN PETER-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//GREEN PETER_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                    },
        'LOP': {'Outflow':'//LOOKOUT POINT-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//LOOKOUT POINT-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//LOOKOUT POINT-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//LOOKOUT POINT-REGULATED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//LOOKOUT POINT-REGULATED OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'PP':'//LOOKOUT POINT-POWER PLANT/FLOW//1DAY/' + F_Part + '/',
                'PP_Max':'//LOOKOUT POINT-POWER PLANT/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'POW_Cap':'//LOOKOUT POINT-POWER PLANT/POWER-CAPACITY//1DAY/' + F_Part + '/',
                'PP_P':'//LOOKOUT POINT-POWER PLANT/POWER//1DAY/' + F_Part + '/',
                'TW':'//LOOKOUT POINT-POWER PLANT/ELEV-TAILWATER//1DAY/' + F_Part + '/',
                'SPWY':'//LOOKOUT POINT-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'Con':'//LOOKOUT POINT-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//LOOKOUT POINT_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                              },
        'HCR': {'Outflow':'//HILLS CREEK-POOL/FLOW-OUT//1DAY/' + F_Part +'/',
                'Inflow':'//HILLS CREEK-POOL/FLOW-IN//1DAY/' + F_Part + '/',
                'Elev':'//HILLS CREEK-POOL/ELEV//1DAY/' + F_Part + '/',
                'RO':'//HILLS CREEK-REGULATED OUTLET/FLOW//1DAY/' + F_Part + '/',
                'RO_Max':'//HILLS CREEK-REGULATED OUTLET/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'PP':'//HILLS CREEK-POWER PLANT/FLOW//1DAY/' + F_Part + '/',
                'PP_Max':'//HILLS CREEK-POWER PLANT/FLOW-MAXLIM//1DAY/' + F_Part + '/',
                'POW_Cap':'//HILLS CREEK-POWER PLANT/POWER-CAPACITY//1DAY/' + F_Part + '/',
                'PP_P':'//HILLS CREEK-POWER PLANT/POWER//1DAY/' + F_Part + '/',
                'TW':'//HILLS CREEK-POWER PLANT/ELEV-TAILWATER//1DAY/' + F_Part + '/',
                'SPWY':'//HILLS CREEK-SPILLWAY/FLOW//1DAY/' + F_Part + '/',
                'Con':'//HILLS CREEK-CONSERVATION/ELEV-ZONE//1DAY/' + F_Part + '/',
                'Unreg':'//HILLS CREEK_IN/FLOW-UNREG//1DAY/' + F_Part + '/',
                              }
        }
    
    ## Read in outlet rating tables and powerplant capacity tables.These ratings need to be applied outside of ResSim because the ratings are being applied to half day flows whereas the ResSim simulation is whole day. These ratings are stored in Excel workbooks in the CONFIG folder. These ratings were exported from ResSim using the  scripts in the ResSim shared scripts folder. Thes are Jython scripts that have to be loaded into ResSim. Then, the ratings spreadsheets that are exported can be coppied over to the CONFIG folder. ResSim should be used to house the most recent rating tables. These rating tables DO NOT account for min or max gate openings. Min and Max gate opening constraints are imposed in ResSim, or not at all. There is a snippet of code later that checks to see if min and max gate openings are violated after the partial day reallocation of flow is complete. 
    
    Outlet_Rating_Tables = pd.read_csv('../Config/ReleaseCapacity.csv', header = None, names = ['Res','Outlet','Elev','Rel_Cap'], index_col=False)
    PowerhouseCapacity_Rating_Tables = pd.read_csv('../Config/PowerhouseCapacity.csv', header = None, names = ['Res','Elev','POW_Cap'], index_col=False)
    
    
    ## Create reservoir and outlet aliass to apply to rating table data so naming is consistant (ResSim uses long names).
    
    res_name_dict = {'Big Cliff':'BCL',
                     'Blue River':'BLU',
                     'Cottage Grove':'COT',
                     'Cougar':'CGR',
                     'Detroit':'DET',
                     'Dexter':'DEX',
                     'Dorena':'DOR',
                     'Fall Creek':'FAL',
                     'Fern Ridge':'FRN',
                     'Foster':'FOS',
                     'Green Peter':'GPR',
                     'Hills Creek':'HCR',
                     'Lookout Point':'LOP'}
    
    Outlet_name_dict = {'Spillway':'SPWY_Max',
                     'Power Plant':'PP_Max',
                     'Regulated Outlet':'RO_Max',
                     'Regulating Outlet':'RO_Max',
                     'Controlled Outlet':'RO_Max',
                     'Upper Controlled Outlet':'RO_Max',
                     'Lower Controlled Outlet':'LRO_Max',
                     'Spillway':'SPWY_Max',
                     'Uncontrolled Outlet':'SPWY_Max',
                     'Diversion Tunnel':'DVT_Max',
                     'SluiceGate':'SGate_Max',
                     }
    
    
    
    
    
    # Apply the aliass to the rating table reservoir and outlet columns for easier code writing.
    PowerhouseCapacity_Rating_Tables = PowerhouseCapacity_Rating_Tables.replace({'Res': res_name_dict})
    Outlet_Rating_Tables = Outlet_Rating_Tables.replace({'Res': res_name_dict})
    Outlet_Rating_Tables = Outlet_Rating_Tables.replace({'Outlet': Outlet_name_dict})
    
    # Res_Outlet = Outlet_Rating_Tables.drop_duplicates(subset=['Outlet','Res'])
    
    
    # Read in all data from dss or pkl file. If no pickle file, writes a pickle file.
    
    def readallpaths(dss_file,path_dict,Res):
            fid = HecDss.Open(dss_file)
            dflist = []
            for alias,path in path_dict.items():
              ts = fid.read_ts(path,window=(startDate,endDate),trim_missing=True)
              times = np.array(ts.pytimes)
              values = ts.values
              DF = pd.DataFrame(values, columns=[alias], index=times)
              dflist.append(DF.copy(deep=True))
            fid.close()
            df1=pd.concat(dflist, axis = 1)
            df1['Res'] = Res
            return df1
    
    df = []
    
    start = time.time()
    
    if Have_Pickle == False: 
        for res, path_dict in Reservoirs.items():
            df.append(readallpaths(DSS,path_dict,res))
        df1=pd.concat(df, axis = 0)
        # if values were daily, Pandas is going to convert end of day value 24:00 to beginning of next day value 00:00, so shift it back.
        df1= df1.shift(-1,freq="D")
        # Write to Pkl so if only spill criteria change don't have to re-read in new data.
        df1.to_pickle('../Data/' + F_Part + '_Consolidated_df1.pkl')
    else: df1 = pd.read_pickle('../Data/' + F_Part + '_Consolidated_df1.pkl')
    
    df1 = df1.reset_index()
    
    end = time.time()
    snippet_Time = end-start
    
    ## Add Maximum Capacity columns by interpolating from the rating tables.
    
    # Create list of unique reservoir-outlet pairs for the outlet max capacity interpolatins to be looped over.
    res_outlet_pairs = Outlet_Rating_Tables[['Res','Outlet']].drop_duplicates().reset_index()
    
    # Sort  big dataframe and outlet rating tables by reservoir-outlet pairs, interpolate outlet capacity in big dataframe by outlet rating table dataframe, and write the interpolated data to the big dataframe.
    
    for i in res_outlet_pairs.index:
        this_res = res_outlet_pairs["Res"].iat[i]
        this_outlet = res_outlet_pairs["Outlet"].iat[i]
        # filter capicity table by reservoir and outlet
        reservoir_filter = Outlet_Rating_Tables["Res"]== this_res
        outlet_filter = Outlet_Rating_Tables["Outlet"] == this_outlet
        filtered_rating_table = Outlet_Rating_Tables[reservoir_filter & outlet_filter]
        
        df_reservoir_filter = df1['Res'] == this_res
        reservoir_df = df1[df_reservoir_filter].copy()
        interpolated_capacity = np.interp(reservoir_df.Elev, filtered_rating_table["Elev"], filtered_rating_table["Rel_Cap"])
        reservoir_df[this_outlet] = interpolated_capacity
        df1.loc[reservoir_df.index, this_outlet] = reservoir_df[this_outlet]
    
    ## Add maximum power generating capacity columns to the by interpolating from the rating tables.
    
    # Similarly filter big dataframe and power capacity dataframe by reservoir, interpolate power production capacity, and copy interpolated data into big dataframe.
    
    for res in PowerhouseCapacity_Rating_Tables['Res'].unique():
        # filter capicity table by reservoir
        reservoir_filter_2 = PowerhouseCapacity_Rating_Tables['Res'] == res
        filtered_powerhouse_table = PowerhouseCapacity_Rating_Tables[reservoir_filter_2]
        # filter big table by reservoir
        df_reservoir_filter = df1['Res'] == res
        reservoir_df = df1[df_reservoir_filter].copy()
        # interpolate capacity
        interpolated_capacity_2 = np.interp(reservoir_df.Elev, filtered_powerhouse_table["Elev"], filtered_powerhouse_table['POW_Cap'])
        df1.loc[reservoir_df.index, "POW_Cap"] = interpolated_capacity_2
    
    ## This section check which alternative is being run and what defines the station service values and outlet allocations. *** If not producing station service during spill operation (likely decision) still need to define primary and secondary outlets for each alternative so flow isn't allocated to penstock during spill ops in Sta-Serv and No-Penstock alternatives.
    
    if F_Part == "STA_SERV--0":
        Station_Service = 'SS1'
        Secondary_Outlet = 'RO'
        Tertiary_Outlet = 'PP'
    elif F_Part == "DISP23_MGO0":
        Station_Service = 'SS2'
        Secondary_Outlet = 'PP'
        Tertiary_Outlet = 'RO'
    elif F_Part == "NO_PP_MGO-0":
        Station_Service = 'SS3'
        Secondary_Outlet = 'RO'
        Tertiary_Outlet = 'PP'
    else:
        # Handle the case when F_Part doesn't match any of the conditions
        Station_Service = 'SS2'
        Secondary_Outlet = 'PP'
        Tertiary_Outlet = 'RO'
    
    # Station service flows are defined here, as is the min power pool elevation. 
    
    SS = {
        'res': ['DET', 'BCL', 'LOP', 'DEX', 'GPR', 'FOS', 'CGR', 'HCR'],
        'SS1': [0, 550, 150, 430, 50, 300, 85, 80],
        # 'SS2': [300, 550, 150, 430, 50, 300, 85, 80],
        'SS2': [0, 0, 0, 0, 0, 0, 0, 0],
        'SS3': [0, 0, 0, 0, 0, 0, 0, 0],
        'Min_PP': [1425, 1130, 819, 634, 887, 609, 1480, 1414]
    }
    
    SS = pd.DataFrame(SS)
    
    
    # Add station service min flows to df1. Start with zeros and write over where appropriate
    
    df1['SS1'] = 0 
    df1['SS2'] = 0 
    df1['SS3'] = 0 

    for res in SS['res'].unique():
        df_reservoir_filter = df1['Res'] == res
        df_Min_Power_Pool_filter = df1['Elev'] > SS.loc[SS['res'] == res, 'Min_PP'].values[0]
        reservoir_df = df1[df_reservoir_filter & df_Min_Power_Pool_filter].copy()
        reservoir_df['SS1']=SS.loc[SS['res'] == res, 'SS1'].values[0]
        reservoir_df['SS2']=SS.loc[SS['res'] == res, 'SS2'].values[0]
        reservoir_df['SS3']=SS.loc[SS['res'] == res, 'SS3'].values[0]
        df1.loc[df_reservoir_filter & df_Min_Power_Pool_filter, ['SS1', 'SS2', 'SS3']] = reservoir_df[['SS1', 'SS2','SS3']]
    
    # Override penstock max rating curve with station service scenario max penstock
    
    if Station_Service == 'SS3':
        df1['PP_Max'] = 0 
    elif Station_Service == 'SS1':
        df1['PP_Max'] = df1['SS1']
    else: pass

    # If not producing power during spill ops, make Station Service flows during spill period zero.


    if Station_Service_During_Spill == False:
        df1['SS1'] = 0 
        df1['SS2'] = 0 
        df1['SS3'] = 0
    else: pass 
    
    
    # Fill in nan values
    
    df1 = df1.fillna(0)
    
    
    ### Calculate alternative release allocations for RO or Spillway spill
    
    # Spillway Release Allocation
    
    # df1['SPWY_SPWY_Aloc'] = df1[['Outflow', Station_Service, 'SPWY_Max']].apply(lambda x: min(x['Outflow'] - x[Station_Service], x['SPWY_Max']), axis=1)

    
    df1['Temp'] = df1['Outflow']- df1[Station_Service]
    df1['SPWY_SPWY_Aloc'] = df1[['Temp','SPWY_Max']].min(axis=1)
    df1 = df1.drop(['Temp'], axis=1)
    df1['Temp'] = df1['Outflow'] - df1['SPWY_SPWY_Aloc']
    df1[Secondary_Outlet + '_SPWY_Aloc'] = df1[['Temp', Secondary_Outlet + '_Max']].min(axis=1)
    df1 = df1.drop(['Temp'], axis=1)
    df1[Tertiary_Outlet + '_SPWY_Aloc'] = df1['Outflow'] - df1['SPWY_SPWY_Aloc'] - df1[Secondary_Outlet + '_SPWY_Aloc']

    
    # RO Release Allocation
    # df1['RO_RO_Aloc'] = df1[['Outflow', Station_Service, 'RO_Max']].apply(lambda x: min(x['Outflow'] - x[Station_Service], x['RO_Max']), axis=1)
    df1['Temp'] = df1['Outflow']- df1[Station_Service]
    df1['RO_RO_Aloc'] = df1[['Temp','RO_Max']].min(axis = 1)
    df1 = df1.drop(['Temp'], axis = 1)
    df1['Temp'] = df1.Outflow - df1.RO_RO_Aloc
    df1['PP_RO_Aloc'] = df1[['Temp','PP_Max']].min(axis = 1)
    df1 = df1.drop(['Temp'], axis = 1)
    df1['SPWY_RO_Aloc'] = df1.Outflow - df1.RO_RO_Aloc - df1.PP_RO_Aloc
    
    # Calculate power for spill and no spill periods. Power is calculated as the difference between the headwater and tailwater elevations multiplied by the specific gravity of water (62.4) and the power generation efficiency estimated as 0.9. Converting to account for a daily timestep reuires division by 737560. Constants are factored out in the POWCON variable.
    
    POWCON = 62.4*.9/737560 
    
    df1['Temp'] =  df1.PP * (df1.Elev - df1.TW) * POWCON
    df1['POW'] = df1[['Temp','POW_Cap']].min(axis  = 1)
    df1['Temp'] = df1.PP_RO_Aloc * (df1.Elev - df1.TW) * POWCON
    df1['POW_RO_Aloc'] = df1[['Temp','POW_Cap']].min(axis  = 1)
    df1['Temp'] =df1.PP_SPWY_Aloc * (df1.Elev - df1.TW) * POWCON
    df1['POW_SPWY_Aloc'] = df1[['Temp','POW_Cap']].min(axis  = 1)
    
    df1 = df1.drop('Temp', axis = 1)
    
    # Calculate Station Service Power
    
    df1['SS_POW'] = df1[Station_Service] * (df1.Elev - df1.TW) * POWCON
    df1['SS_POW'] = df1[['SS_POW','POW_Cap']].min(axis =1)
    
    # Add columns for spill factors that will be populated later. Easist to have these columns even at reservoirs without the outlet. These values will just stay zero if no spill is defined in the CONFIG file.
    
    df1['SPWY_Spill'] = 0
    df1['RO_Spill'] = 0
    df1['PP_Spill'] = 0
    
    
    # subset df1 by reservoir. Could probably pick column names to make the dictionary items smaller and easier to check.
    check2 = {}
    
    a = df1.groupby('Res')
    
    for i in a.groups:
        check2[i] = a.get_group(i)
    
    # Reset the index on df1
    
    df1.index = df1['index']
    df1=df1.drop('index', axis=1)
    
    #### Create all the date columns needed for filtering data later
    df1['Month'] = df1.index.month
    df1['Day'] = df1.index.day
    # Create a calandar year, but non year specific Month-Day on a leap year
    df1['Year'] = 1904
    df1['Month_Day'] = pd.to_datetime(df1[['Year','Month', 'Day']])
    # Create a WY and non year specific WY Month-Day column on a leap year
    df1.Year = df1.index.year
    df1['WY'] = np.where(df1.Month >9, df1.Year + 1, df1.Year)
    df1['Year'] = np.where(df1.Month > 9 , 1903, 1904)
    df1['WY_Month_Day'] = pd.to_datetime(df1[['Year','Month', 'Day']])
    
    # Create BPA  WY and non  WY specific Month-Day column on a leap year
    df1.Year = df1.index.year
    df1['HYDSIM_WY'] = np.where(df1.Month > 6, df1.Year + 1, df1.Year)
    df1['Year'] = np.where(df1.Month > 6 , 1903, 1904)
    df1['HYDSIM_Month_Day'] = pd.to_datetime(df1[['Year','Month', 'Day']])
    df1['Year']=df1.index.year
    
    ## Fill all the NAs. Hopefully you check that nothing imported wrong before you do this.
    df1 = df1.fillna(0)
    
    
    
    # Sort the data by reservoir and add columns indicating if a spill criteria is met and what % of day the spill operation is for. Spill elevation and date criteria is defined in the CONFIG file.
    
    res_dict = {}
    
    a = df1.groupby('Res')
    
    for i in a.groups:
        res_dict[i] = a.get_group(i)
    
    for i in CONFIG.index:
        This_Reservoir = CONFIG.Reservoir.iloc[i]
        This_Outlet = CONFIG.Outlet.iloc[i]
        This_Data = res_dict[This_Reservoir].copy()
        ColNm = CONFIG.ColNm.iloc[i]
        if ColNm not in This_Data.keys():
            This_Data[ColNm] = 0
        if CONFIG.Operator.iloc[i] == '<': 
            This_Data[ColNm] += np.where((This_Data.Month_Day >= CONFIG.Start.iloc[i] ) &
                                                  (This_Data.Month_Day <= CONFIG.End.iloc[i]) &
                                                  (This_Data.Elev < CONFIG.Elev_Criteria.iloc[i]),
                                                  CONFIG.Daily_Factor.iloc[i], 0)
        else: This_Data[CONFIG.ColNm.iloc[i]] += np.where((This_Data.Month_Day >= CONFIG.Start.iloc[i] ) &
                                              (This_Data.Month_Day <= CONFIG.End.iloc[i]) &
                                              (This_Data.Elev > CONFIG.Elev_Criteria.iloc[i]),
                                              CONFIG.Daily_Factor.iloc[i], 0)
        res_dict[This_Reservoir] = This_Data.copy()
    
    
    ## Do all the daily averaging of outlet flows and power calculations
    
    def Spill_Allocation(row):
        RO_Spill = row['RO_Spill'].array
        SPWY_Spill = row['SPWY_Spill'].array
        RO_RO_Aloc = row['RO_RO_Aloc'].array
        PP_RO_Aloc = row['PP_RO_Aloc'].array
        SPWY_RO_Aloc = row['SPWY_RO_Aloc'].array
        POW_RO_Aloc = row['POW_RO_Aloc'].array
        RO_SPWY_Aloc = row['RO_SPWY_Aloc'].array
        PP_SPWY_Aloc = row['PP_SPWY_Aloc'].array
        SPWY_SPWY_Aloc = row['SPWY_SPWY_Aloc'].array
        POW_SPWY_Aloc = row['POW_SPWY_Aloc'].array
        RO = row['RO'].array
        PP = row['PP'].array
        SPWY = row['SPWY'].array
        POW = row['POW'].array
        SS_POW = row['SS_POW'].array
    
        New_RO = np.where(
            RO_Spill > 0,
            RO_RO_Aloc * RO_Spill + RO * (1 - RO_Spill),
            np.where(
                SPWY_Spill > 0,
                RO_SPWY_Aloc * SPWY_Spill + RO * (1 - SPWY_Spill),
                RO
            )
        )
    
        New_PP = np.where(
            RO_Spill > 0,
            PP_RO_Aloc * RO_Spill + PP * (1 - RO_Spill),
            np.where(
                SPWY_Spill > 0,
                PP_SPWY_Aloc * SPWY_Spill + PP * (1 - SPWY_Spill),
                PP
            )
        )
    
        New_SPWY = np.where(
            RO_Spill > 0,
            SPWY_RO_Aloc * RO_Spill + SPWY * (1 - RO_Spill),
            np.where(
                SPWY_Spill > 0,
                SPWY_SPWY_Aloc * SPWY_Spill + SPWY * (1 - SPWY_Spill),
                SPWY
            )
        )
    
        New_POW = np.where(
            RO_Spill > 0,
            POW_RO_Aloc * RO_Spill + POW * (1 - RO_Spill),
            np.where(
                SPWY_Spill > 0,
                POW_SPWY_Aloc * SPWY_Spill + POW * (1 - SPWY_Spill),
                POW
            )
        )
    
    
        row['New_RO'] = New_RO
        row['New_PP'] = New_PP
        row['New_SPWY'] = New_SPWY
        row['New_POW'] = New_POW
        row['New_POW_Less_SS'] = New_POW - SS_POW
    
        return row
    
    for i in res_dict.keys():
        res_dict[i] = Spill_Allocation(res_dict[i].copy())
    
    
    
    # Calculate HYDSIM_Spill
    
    
    for i in res_dict.keys():
        res_dict[i]['Hydsim_Spill'] = res_dict[i]['Outflow'] - res_dict[i]['New_PP']
    
    for i in res_dict.keys():
        res_dict[i]['New_Outflow'] = res_dict[i]['New_PP'] + res_dict[i]['New_RO'] + res_dict[i]['New_SPWY']
    
    
    
    df3 = {}
    
    for df in res_dict.keys():
        df3[df] = res_dict[df].resample('H').ffill()
        df3[df]['PCT'] = df3[df].index.hour/24
    
    
    
    '_____________________________'
    "Creating hourly data for QA_QC with ResReg and Gate Opening Check"
    '______________________________'
    
    
    
    res_dict_H ={}
    
    
    for res in res_dict.keys():
        df = res_dict[res].copy()
        df = df.resample('H').ffill()
        df['PCT']=df.index.hour /24
        df = df[['RO_Spill','SPWY_Spill','PCT','RO_SPWY_Aloc','SPWY_SPWY_Aloc','RO_RO_Aloc','SPWY_RO_Aloc','PP_SPWY_Aloc','PP_RO_Aloc','PP','RO','SPWY','Elev','Outflow','Inflow']].copy()
        
        df['RO_H'] = np.where(
            (df['RO_Spill'] > 0) & (df['RO_Spill'] >= df['PCT']),
            df['RO_RO_Aloc'],
            np.where(
                (df['SPWY_Spill'] > 0) & (df['SPWY_Spill'] >= df['PCT']),
                df['RO_SPWY_Aloc'],
                df['RO']
            )
        )
        df['SPWY_H'] = np.where(
            (df['RO_Spill'] > 0) & (df['RO_Spill'] >= df['PCT']),
            df['SPWY_RO_Aloc'],
            np.where(
                (df['SPWY_Spill'] > 0) & (df['SPWY_Spill'] >= df['PCT']),
                df['SPWY_SPWY_Aloc'],
                df['SPWY']
            )
        )
        df['PP_H'] = np.where(
            (df['RO_Spill'] > 0) & (df['RO_Spill'] >= df['PCT']),
            df['PP_RO_Aloc'],
            np.where(
                (df['SPWY_Spill'] > 0) & (df['SPWY_Spill'] >= df['PCT']),
                df['PP_SPWY_Aloc'],
                df['PP']
            )
        ) 
        res_dict_H[res] = df[["PP_H", "SPWY_H",'RO_H','Elev','Outflow','Inflow','RO_Spill','SPWY_Spill','PCT']]
    
    Gate_Opening = pd.read_pickle(r"..\Data\HR_Rating_Tables\Rating_Tables.pkl")
    
    
    start_time = time.time()
    
    
    Gate_Key = pd.DataFrame({
        'Reservoir': ['CGR', 'DET', 'DET', 'BCL', 'GPR', 'GPR', 'FOS', 'LOP', 'LOP', 'HCR', 'HCR'],
        'Res_Outlet': ['CGR_RO', 'DET_RO', 'DET_SPWY', 'BCL_SPWY', 'GPR_RO', 'GPR_SPWY', 'FOS_SPWY', 'LOP_RO', 'LOP_SPWY', 'HCR_RO', 'HCR_SPWY'],
        'Outlet': ['RO_H', 'RO_H', 'SPWY_H', 'SPWY_H', 'RO_H', 'SPWY_H', 'SPWY_H', 'RO_H', 'SPWY_H', 'RO_H', 'SPWY_H'],
    })
    
    
    for i in Gate_Key.index:
        res = Gate_Key['Reservoir'][i]
        res_outlet = Gate_Key['Res_Outlet'][i]
        outlet = Gate_Key['Outlet'][i]
        closest_elevation_idx = np.abs(Gate_Opening[res_outlet]['Elev'].values[:, np.newaxis] - res_dict_H[res]['Elev'].values).argmin(axis=0).copy()
        closest_elevation = Gate_Opening[res_outlet].loc[closest_elevation_idx].copy()
        res_outflow = res_dict_H[res][outlet].copy()
        res_dict_H[res][res_outlet] = np.where(res_outflow.values < closest_elevation['1G_Min'].values - 15,0,
                                      np.where((res_outflow.values > closest_elevation['1G_Min'].values -15 ) & (res_outflow.values < closest_elevation['1G_Max'].values),1,
                                      np.where((res_outflow.values > closest_elevation['2G_Min'].values) & (res_outflow.values < closest_elevation['2G_Max'].values),2,
                                      np.where((res_outflow.values > closest_elevation['3G_Min'].values) & (res_outflow.values < closest_elevation['3G_Max'].values),3,
                                      np.where((res_outflow.values > closest_elevation['4G_Min'].values) & (res_outflow.values < closest_elevation['4G_Max'].values),4,
                                      np.where((res_outflow.values > closest_elevation['5G_Min'].values) & (res_outflow.values < closest_elevation['5G_Max'].values),5,
                                      np.where((res_outflow.values > closest_elevation['6G_Min'].values) & (res_outflow.values < closest_elevation['6G_Max'].values),6, -1)))))))
    
        # # Get the number of gates for each row in res_dict_H['DET']
        # num_gates = np.zeros(len(res_dict_H[res]), dtype=int)
        # for j, (elevation_idx, outflow) in enumerate(zip(closest_elevation_idx, res_dict_H[res][outlet].values)):
        #     gates_values = Gate_Opening[res_outlet].loc[elevation_idx]
        #     if outflow ==0:
        #         num_gates[j] = 0
        #     elif outflow >= gates_values['1G_Min']-15 and outflow <= gates_values['1G_Max']:
        #         num_gates[j] = 1
        #     elif outflow >= gates_values['2G_Min'] and outflow <= gates_values['2G_Max']:
        #         num_gates[j] = 2
        #     elif outflow >= gates_values['3G_Min'] and outflow <= gates_values['3G_Max']:
        #         num_gates[j] = 3
        #     elif outflow >= gates_values['4G_Min'] and outflow <= gates_values['4G_Max']:
        #         num_gates[j] = 4
        #     else:
        #         num_gates[j] = -1  # Indicates that no gate range was found for the given outflow
    
        # # Add a new column to res_dict_H['DET'] to store the number of gates
        # res_dict_H[res][res_outlet] = num_gates
    
    
    # end_time = time.time()
    
    # Snippet_Time = end_time - start_time
    
    # Write hourly data to DSS
    
    
    outlet_alias_dict = {'SPWY_H':'SPWY','RO_H':'RO','PP_H':'PP', 'Elev':'Elev','Outflow':'Outflow'}
    
    outlets = outlet_alias_dict.keys()
    
    dss_file = os.path.join(folder_path, formatted_date +"_Hourly.dss")
    
    fid = HecDss.Open(dss_file)
    for i in res_dict_H.keys():
        for j in outlets:
            if outlet_alias_dict[j] in Reservoirs[i].keys():
                pathname = Reservoirs[i][outlet_alias_dict[j]]
                pathname = pathname.replace('1DAY','1HOUR')
                tsc = TimeSeriesContainer()
                tsc.pathname = pathname
                # a = res_dict['CGR'].index[0]
                # tsc.startDateTime = "29SEP1929 00:00:00"
                a = res_dict_H[i][j]
                tsc.startDateTime = str(a.index[0])
                tsc.numberValues = len(a)
                tsc.units = "cfs"
                tsc.type = "INST"
                tsc.interval = 1
                tsc.values = a.to_numpy()
                fid.deletePathname(tsc.pathname)
                fid.put_ts(tsc)
                ts = fid.read_ts(pathname)
    fid.close()
    
    fid = HecDss.Open(dss_file)
    for i in res_dict_H.keys():
        for j in Gate_Key.index:
            if Gate_Key['Res_Outlet'][j] in res_dict_H[i].keys():
                pathname = '/A_Part/' + i + '/' + Gate_Key['Res_Outlet'][j] + '//1Hour//'
                tsc = TimeSeriesContainer()
                tsc.pathname = pathname
                # a = res_dict['CGR'].index[0]
                # tsc.startDateTime = "29SEP1929 00:00:00"
                a = res_dict_H[i][Gate_Key['Res_Outlet'][j]]
                tsc.startDateTime = str(a.index[0])
                tsc.numberValues = len(a)
                tsc.units = "gates"
                tsc.type = "INST"
                tsc.interval = 1
                tsc.values = a.to_numpy()
                fid.deletePathname(tsc.pathname)
                fid.put_ts(tsc)
                ts = fid.read_ts(pathname)
    fid.close()
    
    
    # Total outflow check - TOTAL OUTFLOW SHOULD NOT CHANGE!
    
    outflow_check = pd.DataFrame([])
    
    for i in res_dict.keys():
        outflow_check[i] = res_dict[i].Outflow - res_dict[i].New_Outflow
    
    outlet_alias_dict = {'New_SPWY':'SPWY','New_RO':'RO','New_PP':'PP'}
    outlets = outlet_alias_dict.keys()
    
    Outlet_Specific_Check = {}
    
    for i in res_dict.keys():
        Outlet_Specific_Check[i] = pd.DataFrame([])
        Outlet_Specific_Check[i]['SPWY'] = res_dict[i].SPWY - res_dict[i].New_SPWY
        Outlet_Specific_Check[i]['RO'] = res_dict[i].RO - res_dict[i].New_RO
        Outlet_Specific_Check[i]['PP'] = res_dict[i].PP - res_dict[i].New_PP
        Outlet_Specific_Check[i]['Outflow'] = res_dict[i].Outflow - res_dict[i].New_Outflow
    
        # For Fish Benefit Workbook

    outlet_alias_dict = {'New_SPWY':'SPWY','New_RO':'RO','New_PP':'PP', 'Elev':'Elev','Outflow':'Outflow'}
    outlets = outlet_alias_dict.keys()


    FBW_Input = {}
    for i in res_dict.keys():
        for j in outlets:
            if outlet_alias_dict[j] in Reservoirs[i].keys():
                if i not in FBW_Input:
                    FBW_Input[i] = pd.DataFrame()  # Initialize FBW_Input[i] as a DataFrame if it doesn't exist
                FBW_Input[i].loc[:, j] = res_dict[i][j]  # Assuming res_dict[i][j] is a Series
                New_Column_Names = {'New_SPWY':'Spillway','New_RO':'Regulating Outlet','New_PP':'Penstock', 'Elev':'Elevation','Outflow':'Total Outflow'}
                FBW_Input[i]=FBW_Input[i].rename(columns=New_Column_Names)


    # Create PNCA formatted tables (14P WY)
    
    WY_Pivot = {}
    
    for i in res_dict.keys():
        WY_Pivot[i] = res_dict[i].pivot_table('New_POW','WY_Month_Day','WY')
    
    
    PNCA_Periods = [
        ("Oct","10-01-1903","10-31-1903"),
        ("Nov","11-01-1903","11-30-1903"),
        ("Dec","12-01-1903","12-31-1903"),
        ("Jan","01-01-1904","01-31-1904"),
        ("Feb","02-01-1904","02-29-1904"),
        ("Mar","03-01-1904","03-31-1904"),
        ("Apr1","04-01-1904","04-15-1904"),
        ("Apr2","04-16-1904","04-30-1904"),
        ("May","05-01-1904","05-31-1904"),
        ("Jun","06-01-1904","06-30-1904"),
        ("Jul","07-01-1904","07-31-1904"),
        ("Aug1","08-01-1904","08-15-1904"),
        ("Aug2","08-16-1904","08-31-1904"),
        ("Sep","09-01-1904","09-30-1904"),
        ]
    
    HYDSIM_Periods = [
        ("Jul","07-01-1903","07-31-1903"),
        ("Aug1","08-01-1903","08-15-1903"),
        ("Aug2","08-16-1903","08-31-1903"),
        ("Sep","09-01-1903","09-30-1903"),
        ("Oct","10-01-1903","10-31-1903"),
        ("Nov","11-01-1903","11-30-1903"),
        ("Dec","12-01-1903","12-31-1903"),
        ("Jan","01-01-1904","01-31-1904"),
        ("Feb","02-01-1904","02-29-1904"),
        ("Mar","03-01-1904","03-31-1904"),
        ("Apr1","04-01-1904","04-15-1904"),
        ("Apr2","04-16-1904","04-30-1904"),
        ("May","05-01-1904","05-31-1904"),
        ("Jun","06-01-1904","06-30-1904"),
        ]
    
    HYDSIM_Periods = pd.DataFrame(HYDSIM_Periods, columns=["Period","Start","End"])
    
    PNCA_Periods = pd.DataFrame(PNCA_Periods, columns=["Period","Start","End"])
    
    def create_pivot_tables(res_dict, value_col, index_col, columns_col):
        pivot_tables = {}
        for key in res_dict.keys():
            pivot_tables[key] = res_dict[key].pivot_table(value_col, index_col, columns_col)
        return pivot_tables
    
    def create_masks(mask_df, periods, date_col='Date'):
        for i in periods.index:
            mask_df[periods.Period[i]] = mask_df[date_col].between(periods.Start[i], periods.End[i]).copy(deep=True)
        return mask_df
    
    def apply_masks_to_periods(pivot_tables, mask_df):
        result = {}
        for key in pivot_tables.keys():
            result[key] = pd.DataFrame()
            for period in mask_df.keys():
                result[key][period] = pivot_tables[key][(mask_df[period] == True)].mean()
        return result
    
    # Create pivot tables
    WY_Pivot = create_pivot_tables(res_dict, 'New_POW', 'WY_Month_Day', 'WY')
    HYDSIM_Unreg_Pivot = create_pivot_tables(res_dict, 'Unreg', 'HYDSIM_Month_Day', 'HYDSIM_WY')
    HYDSIM_QH_QL_Pivot = create_pivot_tables(res_dict, 'Outflow', 'HYDSIM_Month_Day', 'HYDSIM_WY')
    HYDSIM_Spill_Pivot = create_pivot_tables(res_dict, 'Hydsim_Spill', 'HYDSIM_Month_Day', 'HYDSIM_WY')
    
    # Create masks
    PNCA_Mask_DF = create_masks(pd.DataFrame({'Date': WY_Pivot[list(res_dict.keys())[0]].index}), PNCA_Periods)
    HYDSIM_Mask_DF = create_masks(pd.DataFrame({'Date': HYDSIM_Unreg_Pivot[list(res_dict.keys())[0]].index}), HYDSIM_Periods)
    
    # Set index and drop date columns
    PNCA_Mask_DF.index = PNCA_Mask_DF.Date
    PNCA_Mask_DF = PNCA_Mask_DF.drop(['Date'], axis=1)
    
    HYDSIM_Mask_DF.index = HYDSIM_Mask_DF.Date
    HYDSIM_Mask_DF = HYDSIM_Mask_DF.drop(['Date'], axis=1)
    
    # Apply masks to periods
    BPA_14P_POW = apply_masks_to_periods(WY_Pivot, PNCA_Mask_DF)
    HYDSIM_Unreg = apply_masks_to_periods(HYDSIM_Unreg_Pivot, HYDSIM_Mask_DF)
    HYDSIM_QH_QL = apply_masks_to_periods(HYDSIM_QH_QL_Pivot, HYDSIM_Mask_DF)
    HYDSIM_Spill = apply_masks_to_periods(HYDSIM_Spill_Pivot, HYDSIM_Mask_DF)
    
    
    # Format HYDSIM spill and unreg tables to match old VBA script format for submission to BPA for HYDSIM or for checking against old results
    
    First_Half = {}
    Second_Half = {}
    HYDSIM_Spill_14P = {}
    
    for res in HYDSIM_Spill.keys():
        First_Half[res] = HYDSIM_Spill[res][['Jul','Aug1','Aug2','Sep','Oct','Nov','Dec']].copy()
        First_Half[res].columns = [1,2,3,4,5,6,7]
        First_Half[res]['Half'] = 1
        Second_Half[res] = HYDSIM_Spill[res][['Jan','Feb','Mar','Apr1','Apr2','May','Jun']].copy()
        Second_Half[res].columns = [1,2,3,4,5,6,7]
        Second_Half[res]['Half'] = 2
        HYDSIM_Spill_14P[res] = pd.concat([First_Half[res], Second_Half[res]], axis=0)
        HYDSIM_Spill_14P[res]['year'] = HYDSIM_Spill_14P[res].index
        HYDSIM_Spill_14P[res] = HYDSIM_Spill_14P[res].sort_values(by=['year','Half'], ascending=True)
    
    # Calculate End of Month elevations for HYDSIM
    
    HYDSIM_EOP_Elev = pd.DataFrame([])
    
    for i in res_dict.keys(): 
        Mask_EOM = (res_dict[i].index.is_month_end | 
                (res_dict[i].index.day == 15) & 
                ((res_dict[i].index.month == 4) | (res_dict[i].index.month == 8)))
        HYDSIM_EOP_Elev[i]= res_dict[i]['Elev'][Mask_EOM]
    
    HYDSIM_EOP_Elev.to_excel(os.path.join(folder_path, 'EOP_ELEV_' + F_Part + '_' + formatted_date + '.xlsx'))
    
    CONFIG.to_excel(os.path.join(folder_path, 'CONFIG_' + F_Part + '_' + formatted_date + '.xlsx'), startrow=5, index=False)
    

    # Elevations for Dennis

    Elevation_Pivot = {}
    for i in res_dict.keys():
        temp = res_dict[i]
        temp['Month'] = temp.index.month
        temp['Day'] = temp.index.day
        temp['Year'] = 1904
        temp['Month_Day'] = pd.to_datetime(temp[['Year','Month','Day']])
        temp['Year'] = temp.index.year
        Elevation_Pivot[i]=temp.pivot(index='Month_Day',columns = 'Year',values = 'Elev')


    # Write HydSim and FBW output to Excel
    
    
    def write_data_to_excel(data, filename):
        # Create a Pandas Excel writer using xlsxwriter as the engine
        writer = pd.ExcelWriter(filename, engine='xlsxwriter')
    
        # Iterate through the dictionary and write each dataframe to a separate sheet
        for sheet_name, df in data.items():
            df.to_excel(writer, sheet_name=sheet_name, index=True)
    
        # Save the Excel file

        writer.close()
    
    write_data_to_excel(FBW_Input, os.path.join(folder_path, 'FBW_Input_' + F_Part + '_' + formatted_date + '.xlsx'))
    write_data_to_excel(Elevation_Pivot, os.path.join(folder_path, 'Elevation_Pivot_' + F_Part + '_' + formatted_date + '.xlsx'))
    write_data_to_excel(BPA_14P_POW, os.path.join(folder_path, 'BPA_14P_POW_' + F_Part + '_' + formatted_date + '.xlsx'))
    write_data_to_excel(HYDSIM_QH_QL, os.path.join(folder_path, 'HYDSIM_QH_QL_' + F_Part + '_' + formatted_date + '.xlsx'))
    write_data_to_excel(HYDSIM_Unreg, os.path.join(folder_path, 'HYDSIM_Unreg_' + F_Part + '_' + formatted_date + '.xlsx'))
    write_data_to_excel(HYDSIM_Spill, os.path.join(folder_path, 'HYDSIM_Spill_' + F_Part + '_' + formatted_date + '.xlsx'))
    write_data_to_excel(HYDSIM_Spill_14P, os.path.join(folder_path, 'HYDSIM_Spill_14P_' + F_Part + '_' + formatted_date + '.xlsx'))
    
    
    ### Write outputs to OUT folder
    
    # Write res_dict to pkl. This is ALL data, raw and calculated, for each reservoir, on a daily time-step for the POR
    
    pd.to_pickle(res_dict, os.path.join(folder_path, F_Part + '_All_Data' + '.pkl'))
    
    # Write new spill timeseries to DSS in OUT folder (Also has additional output of interest to others)
    
    outlet_alias_dict = {'New_SPWY':'SPWY','New_RO':'RO','New_PP':'PP','New_POW':'PP_P', 'Elev':'Elev','Outflow':'Outflow'}
    
    outlets = outlet_alias_dict.keys()
    
    dss_file = os.path.join(folder_path, formatted_date +".dss")
    
    fid = HecDss.Open(dss_file)
    for i in res_dict.keys():
        for j in outlets:
            if outlet_alias_dict[j] in Reservoirs[i].keys():
                pathname = Reservoirs[i][outlet_alias_dict[j]]
                tsc = TimeSeriesContainer()
                tsc.pathname = pathname
                # a = res_dict['CGR'].index[0]
                # tsc.startDateTime = "29SEP1929 00:00:00"
                a = res_dict[i][j].shift(1,freq='D')
                tsc.startDateTime = str(a.index[0])
                tsc.numberValues = len(a)
                tsc.units = "cfs"
                tsc.type = "INST"
                tsc.interval = 1
                tsc.values = a.to_numpy()
                fid.deletePathname(tsc.pathname)
                fid.put_ts(tsc)
                ts = fid.read_ts(pathname)
    fid.close()
    
    # FBW_Input = pd.DataFrame()
    # for i in res_dict.keys():
    #     for j in outlets:
    #         if outlet_alias_dict[j] in Reservoirs[i].keys():
    #             pathname = Reservoirs[i][outlet_alias_dict[j]]
    #             FBW_Input[pathname] = res_dict[i][j].shift(1,freq='D')

    # FBW_Input.to_excel(os.path.join(folder_path, 'FBW_Input2_' + F_Part + '_' + formatted_date + '.xlsx'))


    ## Validation Plots
    
    # Normal Operations
    
    for i in res_dict.keys():
        Plot_Start = "01-01-2016"
        Plot_End = "12-01-2016"
        df2 = res_dict[i][(res_dict[i].index < Plot_End) & (res_dict[i].index > Plot_Start)]
        fig, (axes1, axes2) = plt.subplots(2,1, figsize = (6.5,10))
        axes1.set_xlabel('Date')
        axes1.set_ylabel('CFS')
        axes2.set_xlabel('Date')
        axes2.set_ylabel('FEET')
    
        fig.suptitle(i + '_Normal_Ops', y= .93)
        axes1.plot(df2.index,df2.Outflow,
                     df2.index,df2.RO,
                     df2.index, df2.PP,
                     df2.index, df2.SPWY,
                     )
        axes1.legend(['Outflow','RO','PP','SPWY'],loc="best")
        axes2.plot(df2.index,df2.Elev,
                     df2.index,df2.Con)
        axes2.legend(['Elev','RC'],loc="best") 
        
        plt.savefig(os.path.join(folder_path, i + '_' + F_Part + '_Normal_Ops' + '.png'))
        plt.close('all')
    
    # Spill Operations
    
        fig2, (axes1, axes2) = plt.subplots(2,1, figsize = (6.5,10))
        axes1.set_xlabel('Date')
        axes1.set_ylabel('CFS')
        axes2.set_xlabel('Date')
        axes2.set_ylabel('FEET')
    
        fig2.suptitle(i + '_Spill_Ops', y= 0.92)
        axes1.plot(df2.index,df2.New_Outflow,
                     df2.index,df2.New_RO,
                     df2.index, df2.New_PP,
                     df2.index, df2.New_SPWY,
                     )
        axes1.legend(['Outflow','RO','PP','SPWY'],loc="best")
        axes2.plot(df2.index,df2.Elev,
                     df2.index,df2.Con)
        axes2.legend(['Elev','RC'],loc="best")
        
        plt.savefig(os.path.join(folder_path, i + '_' + F_Part + '_Spill_Ops' + '.png'))
        plt.close('all')
    
    # Power Comparison
    
        plt.figure(figsize = (6.5,5))
        plt.title(i)
        plt.xlabel('Date')
        plt.ylabel('MW')
        plt.plot(df2.index, df2.POW,
                 df2.index,df2.New_POW,
                 df2.index,df2.PP_P)
        plt.legend(['Original_Pow','Spill_Op_Pow','ResSim_Pow'],loc = 'best')
        plt.savefig(os.path.join(folder_path, i + '_' + F_Part + 'Power_Comparison' + '.png'))
        plt.close('all')
    
    
    end = time.time()
    
    sim_time = (end - start)/60
    return(sim_time)

calls = []



for F_Part in all_F_Parts:

    calls.append(delayed(Spill_Processing)(F_Part))

 

Parallel(n_jobs=-2, max_nbytes=None)(calls)




#for F_Part in all_F_Parts[0]:
#    run_my_stuff(F_Part)






