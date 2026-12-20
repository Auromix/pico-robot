package org.auromix.picorobot;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Typeface;
import java.util.Locale;

/** One reusable atlas. All UI stays in the XR world, including the help and recovery paths. */
final class Dashboard {
    private final Bitmap image = Bitmap.createBitmap(1800,1286,Bitmap.Config.ARGB_8888);
    private final Canvas c = new Canvas(image);
    private final Paint ink = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG);
    private final Typeface title = Typeface.create("sans-serif",Typeface.BOLD);
    private final Typeface regular = Typeface.create("sans-serif-medium",Typeface.NORMAL);
    private final int navy=0xff101c2d, tile=0xff1d2c40, edge=0xff374960, dim=0xffa9bfd5,
            snow=0xfff1f7ff, mint=0xff5af3c6, blue=0xff3186ff, ice=0xff7ecfff,
            honey=0xffffbe63, danger=0xffff7a6c;
    private boolean english;
    private String tr(String zh,String en) { return english ? en : zh; }
    private void paint(int color) {
        ink.setStyle(Paint.Style.FILL);
        ink.setColor(color);
    }
    private void rect(float x,float y,float w,float h,float radius,int color) {
        paint(color);
        c.drawRoundRect(x,y,x+w,y+h,radius,radius,ink);
    }
    private void dot(float x,float y,float r,int color) {
        paint(color);
        c.drawCircle(x,y,r,ink);
    }
    private void line(float x,float y,float a,float b,float width,int color) {
        paint(color);
        ink.setStrokeCap(Paint.Cap.ROUND);
        ink.setStrokeWidth(width);
        c.drawLine(x,y,a,b,ink);
    }
    private void txt(String text,float x,float baseline,float size,int color,boolean bold,float width,boolean center) {
        paint(color);
        ink.setTextAlign(center?Paint.Align.CENTER:Paint.Align.LEFT);
        ink.setTypeface(bold?title:regular);
        ink.setTextSize(size);
        float span=ink.measureText(text);
        if(span>width)ink.setTextSize(size*width/span);
        c.drawText(text,x,baseline,ink);
    }
    private void text(String s,float x,float y,float size,int color,float width) {
        txt(s,x,y,size,color,false,width,false);
    }
    private void strong(String s,float x,float y,float size,int color,float width) {
        txt(s,x,y,size,color,true,width,false);
    }
    private void panel(int w,int h) {
        rect(4,4,w-8,h-8,46,edge);
        rect(7,7,w-14,h-14,43,navy);
    }
    private void button(float x,float y,float w,float h,int normal,boolean hover) {
        if(hover) {
            rect(x,y,w,h,27,mint);
            rect(x+5,y+5,w-10,h-10,22,0xff1a4a52);
        } else rect(x,y,w,h,27,normal);
    }
    private void next(int x,int y,int color) {
        line(x-8,y-13,x+5,y,6,color);
        line(x+5,y,x-8,y+13,6,color);
    }
    private String mode(int n) {
        return new String[]{tr("自动取放","Auto transfer"),tr("手动控制","Manual"),tr("辅助对准","Alignment assist"),tr("外部算法","Host policy")}[n];
    }
    private void selector(String name,int[] a) {
        panel(560,820);
        strong(tr("实验设置","Workcell"),42,85,53,snow,380);
        rect(454,51,57,7,4,dim);dot(490,55,10,dim);
        rect(454,76,57,7,4,dim);dot(467,80,10,dim);
        if(a[6]!=0) {
            text(tr("本地回放 · 已断开仿真","Replay · simulation off"),46,196,37,mint,473);
            strong(time(a[13])+" s",46,264,56,snow,472);
            for(int i=0;i<2;++i) {
                int y=310+i*164;
                button(30,y,500,144,tile,a[9]==11+i);
                strong(i==0?tr("回退 1 秒","Back 1 s"):tr("前进 1 秒","Forward 1 s"),64,y+90,45,snow,442);
            }
            text(tr("点回放键可退出","Select Replay to exit"),46,732,36,dim,476);
            return;
        }
        String[] keys={tr("机器人","ROBOT"),tr("控制算法","POLICY"),
                a[0]==0?tr("开始操作","CONTROL"):tr("当前机械臂","ACTIVE ARM"),tr("仿真位置","SIMULATOR")};
        String[] vals={name,mode(a[0]),a[0]==0?tr("切换到手动","Take control"):
                (a[2]==2?(a[1]==0?tr("左臂","Left"):tr("右臂","Right")):tr("单臂 · 指引","Single · Help")),
                a[3]==0?tr("头显本机","On headset"):a[21]!=0?"Newton · USB":tr("主机 · USB","Host · USB")};
        for(int j=0;j<4;++j) {
            int y=139+164*j;
            button(30,y,500,147,tile,a[9]==j+1);
            text(keys[j],61,y+51,34,dim,403);
            strong(vals[j],61,y+112,49,j==3?mint:snow,395);
            next(486,y+76,a[9]==j+1?mint:ice);
        }
    }
    private String time(int tenth) { return String.format(Locale.ROOT,"%.1f",tenth*.10); }
    private void meter(int y,String what,String value,float fraction,int accent,boolean done) {
        text(what,46,y+29,37,dim,466);
        strong(value,46,y+92,54,done?mint:snow,420);
        rect(47,y+119,460,13,7,edge);
        if(fraction>0)rect(47,y+119,460*Math.min(1,fraction),13,7,done?mint:accent);
        if(done){
            line(459,y+70,472,y+82,7,mint);
            line(472,y+82,498,y+54,7,mint);
        }
    }
    private void instruments(int[] a) {
        c.save(); c.translate(560,0);
        panel(560,820);
        if(a[7]!=0) {
            strong(tr("操作指引","Controls"),43,84,52,snow,473);
            if((a[0]==1||a[0]==2)&&a[6]==0) {
                text(tr("点按微调夹爪位置","Jog the gripper in steps"),43,155,37,ice,475);
                String[] labels={tr("向左","Left"),tr("向右","Right"),tr("向前","Away"),tr("向后","Near"),tr("上升","Raise"),tr("下降","Lower"),
                        a[24]>50?tr("松开夹爪","Release"):tr("闭合夹爪","Close gripper")};
                for(int j=0;j<7;++j){
                    int y=j==6?566:200+j/2*121,x=j==6?30:30+j%2*255,w=j==6?500:245;
                    button(x,y,w,109,j==6?blue:tile,a[9]==j+13);
                    txt(labels[j],x+w*.5f,y+70,44,snow,true,w-26,true);
                }
                text(tr("左右 / 前后 20 mm · 升降 50 mm","XY 20 mm   /   Z 50 mm"),39,750,32,dim,484);
            } else {
                String[] lines={
                    tr("选择操作","Select a control"),
                    tr("手柄指向后扣扳机","Point and pull trigger"),
                    tr("或用手指捏合","or point and pinch"),
                    tr("无输入时头向停留 1.5 秒","Head dwell 1.5 s when idle"),
                    tr("手动模式","Manual control"),
                    tr("按住侧握键移动手柄","Hold grip and move"),
                    tr("扳机开合夹爪","Trigger closes jaws"),
                    tr("也可点指引用步进按钮","Help opens jog controls")};
                for(int j=0;j<8;++j) {
                    int y=180+j*70+(j>=4?55:0);
                    if(j%4==0)strong(lines[j],42,y,45,mint,475);
                    else text(lines[j],42,y,37,snow,475);
                }
            }
        }else{
            strong(tr("取放任务","Transfer"),44,86,53,snow,355);
            dot(487,66,13,a[19]!=0?mint:blue);
            meter(143,tr("最大抬升","Peak lift"),a[14]+" / 100 mm",a[14]/100f,blue,a[14]>=100);
            meter(320,tr("连续夹持","Best hold"),time(a[15])+" / 3.0 s",a[15]/30f,blue,a[15]>=30);
            meter(497,tr("目标区静置","Settled in target"),time(a[16])+" / 1.0 s",a[16]/10f,blue,a[16]>=10);
            rect(31,679,498,104,24,tile);
            text(tr("指尖接触","Contact"),55,745,37,dim,190);
            for(int i=0;i<2;++i){
                int x=312+111*i;
                boolean on=a[17+i]>0;
                dot(x,732,12,on?mint:edge);
                strong(i==0?"L":"R",x+25,746,39,on?mint:dim,61);
            }
        }
        c.restore();
    }
    private void icon(int id,float x,float y,boolean paused,int color) {
        c.save();c.translate(x,y);
        ink.setStrokeCap(Paint.Cap.ROUND);
        switch(id) {
            case 0:
                if(paused){
                    Path p=new Path();p.moveTo(-19,-25);p.lineTo(24,0);p.lineTo(-19,25);p.close();paint(color);c.drawPath(p,ink);
                } else {rect(-21,-24,15,48,5,color);rect(6,-24,15,48,5,color);} break;
            case 1:
                paint(color);ink.setStyle(Paint.Style.STROKE);ink.setStrokeWidth(7);
                c.drawArc(new RectF(-24,-24,24,24),-181,298,false,ink);
                line(-25,1,-30,-18,7,color);line(-24,1,-8,-7,7,color);break;
            case 2:
                paint(color);ink.setStyle(Paint.Style.STROKE);ink.setStrokeWidth(5);
                c.drawCircle(0,0,26,ink);txt("?",0,15,43,color,true,42,true);break;
            case 3:
                paint(color);ink.setStyle(Paint.Style.STROKE);ink.setStrokeWidth(5);
                c.drawCircle(0,0,26,ink);dot(0,0,14,danger);break;
            case 4:
                line(-25,-21,-25,21,7,color);line(-11,0,21,-20,7,color);line(-11,0,21,20,7,color);line(21,-20,21,20,7,color);break;
            case 5:
                txt("中 / A",0,16,40,color,true,150,true);break;
        }
        c.restore();
    }
    private void bar(int[] a){
        c.save();c.translate(0,820);panel(1600,226);
        String[] labels={a[10]!=0?tr("重试","Retry"):(a[5]!=0?tr("继续","Resume"):tr("暂停","Pause")),tr("重置","Reset"),
                a[7]!=0?tr("任务","Task"):tr("指引","Help"),a[8]!=0?tr("停止录制","Stop"):(a[20]!=0?tr("确认录制","Confirm"):tr("录制","Record")),
                a[6]!=0?tr("退出回放","Exit replay"):tr("回放","Replay"),tr("English","中文")};
        for(int j=0;j<6;++j) {
            int x=18+j*261;
            boolean disabled=(j==3&&a[6]!=0)||(j==4&&(a[8]!=0||a[23]==0));
            int fill=j==0?blue:(j==3&&a[8]!=0?0xff6d323b:(j==2&&a[7]!=0||j==4&&a[6]!=0?0xff126653:tile));
            int color=disabled?0xff72879d:snow;
            button(x,16,254,194,fill,a[9]==5+j&&!disabled);
            icon(j,x+127,78,a[5]!=0||a[10]!=0,color);
            txt(labels[j],x+127,172,47,color,true,219,true);
        }
        c.restore();
    }
    private String phase(int[] a){
        if(a[20]!=0)return tr("再次点录制确认","Confirm recording");
        if(a[6]!=0)return tr("本地回放","Local replay");
        if(a[10]!=0)return tr("仿真已冻结","Simulation stopped");
        if(a[3]!=0&&a[4]!=3)return tr("连接主机中","Connecting");
        if(a[5]!=0)return tr("已暂停","Paused");
        if(a[19]!=0)return tr("取放完成","Transfer complete");
        if(a[12]!=0)return tr("超出工作范围","Out of reach");
        if(a[0]!=0)return a[22]!=0?tr("正在控制","Controlling"):mode(a[0]);
        int t=a[13];
        if(t<17)return tr("靠近方块","Approach");
        if(t<25)return tr("夹紧方块","Grasp");
        if(t<35)return tr("抬起方块","Lift");
        if(t<69)return tr("保持夹持","Hold");
        if(t<87)return tr("移向目标","Transfer");
        if(t<98)return tr("放下方块","Lower");
        return tr("松开并验证","Release");
    }
    private String hint(int[] a){
        if(a[20]!=0)return tr("仅保存到本机 · 包含位姿、手部和仿真状态","Local file · poses, hands and simulation state");
        if(a[6]!=0)return tr("回放时不发送控制指令","No controls sent during replay");
        if(a[10]!=0)return a[4]==5?tr("请核对主机与头显的机型版本","Check robot pack versions"):
            tr("检查 USB 与主机服务，点重试或切回本机","Check USB and server. Retry or choose headset");
        if(a[3]!=0&&a[4]!=3)return tr("首次加载物理模型可能需要一些时间","First physics load may take a moment");
        if(a[0]==1||a[0]==2)return tr("侧握移动 · 扳机夹取 · 点指引可步进","Hold grip to move · Trigger to close · Help for jog");
        if(a[0]==3)return tr("由主机提供目标，点暂停可冻结","Targets from host · Pause to freeze");
        if(a[19]!=0)return tr("方块已在目标区内静置 1 秒","Block stable inside target for one second");
        return tr("手柄或捏合选择 · 无设备时头向停留选择","Select with trigger, pinch or head dwell");
    }
    private void header(int[] a){
        c.save();c.translate(0,1046);panel(1800,240);
        rect(42,48,116,116,32,blue);
        line(70,133,130,133,10,snow);line(90,126,82,83,12,snow);line(82,83,126,97,12,snow);
        dot(82,83,15,snow);dot(82,83,6,blue);line(119,94,111,112,6,snow);line(134,99,129,116,6,snow);
        strong("PICO Robot",188,106,63,snow,400);
        text("A U R O M I X",191,163,32,dim,328);
        line(581,48,581,165,3,edge);
        strong(phase(a),631,101,57,a[10]!=0?danger:a[19]!=0?mint:snow,690);
        text(hint(a),633,162,36,dim,797);
        if(a[8]!=0){dot(1410,80,15,danger);}
        button(1480,28,292,161,tile,a[9]==20);
        txt(tr("回正","Recenter"),1626,126,47,snow,true,267,true);
        rect(50,203,1698,9,4,edge);
        if(a[25]>0)rect(50,203,1698*a[25]/1000f,9,4,a[19]!=0?mint:blue);
        c.restore();
    }
    Bitmap paintDashboard(String name,int[] a){
        english=a[11]!=0;
        image.eraseColor(Color.TRANSPARENT);
        selector(name,a);
        instruments(a);
        bar(a);
        header(a);
        return image;
    }
}
