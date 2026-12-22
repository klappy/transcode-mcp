#!/bin/zsh
# Replace the background of a signer clip with a clean static plate. ffmpeg only.
#   mask-source.sh FFMPEG SOURCE.mkv PLATE.ppm OUT.mkv [extra ffmpeg output args]
# NOLABEL=1 also replaces the verse label box (top right) with the plate, for the test where the app draws the label.
# Sources are 50 fps; frames pair by index.
# The signer mask is every pixel that differs from the plate by more than 10 of 255 in brightness or colour,
# grown by two pixels and feathered. Anything that is not background (signer, verse label, captions) is kept.
FF=$1; SRC=$2; PLATE=$3; OUT=$4; shift 4
WH=$($FF -hide_banner -i $SRC 2>&1 | grep -oE ', [0-9]{3,4}x[0-9]{3,4}' | head -1 | tr -d ', ')
nice -n 19 $FF -v error -y -threads 2 -filter_complex_threads 2 -i $SRC -framerate 50 -loop 1 -i $PLATE -filter_complex "
[1:v]settb=1/50,setpts=N,scale=${WH/x/:}:flags=bicubic:out_color_matrix=bt709:out_range=tv,format=yuv444p,split=2[p][p2];
[0:v]settb=1/50,setpts=N,format=yuv444p,split=2[f][f2];
[f2][p2]blend=all_mode=difference:shortest=1,extractplanes=y+u+v[r][g][b];
[r][g]blend=all_mode=lighten[rg];[rg][b]blend=all_mode=lighten,lut=y='if(gt(val,10),255,0)',${NOLABEL:+drawbox=x=iw*0.73:y=0:w=iw*0.27:h=ih*0.15:color=black:t=fill,lut=y='if(lt(val,60),0,val)',}dilation,dilation,gblur=sigma=1.2,format=gray,split=3[m1][m2][m3];[m1][m2][m3]mergeplanes=0x001020:yuv444p[m];
[p][f][m]maskedmerge,format=yuv420p[o]" -map "[o]" -an -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv "$@" $OUT
