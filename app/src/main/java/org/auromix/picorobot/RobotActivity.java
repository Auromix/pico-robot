package org.auromix.picorobot;

import android.app.NativeActivity;
import android.content.pm.ApplicationInfo;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.view.WindowManager;
import android.util.Log;
import java.io.FileOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;

public class RobotActivity extends NativeActivity {
    private Dashboard dashboard;
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }
    public Bitmap panel(String robot,int[] data) {
        if(dashboard==null)dashboard=new Dashboard();
        return dashboard.paintDashboard(robot,data);
    }
    public String debugScenario() {
        if((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE)==0)return "";
        String scenario=getIntent().getStringExtra("scenario");
        return scenario==null?"":scenario;
    }
    public String folder(){
        File dir=getExternalFilesDir(null);
        if(dir==null)dir=getFilesDir();
        return dir.getAbsolutePath();
    }
    /** Debug-only readback of our virtual framebuffer. No device or passthrough pixels. */
    public void exportFrame(ByteBuffer bytes,int width,int height,String name) {
        if((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE)==0)return;
        Bitmap bitmap=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);
        bitmap.copyPixelsFromBuffer(bytes);
        try(FileOutputStream out=new FileOutputStream(new File(folder(),name+".png"))){
            if(!bitmap.compress(Bitmap.CompressFormat.PNG,100,out))throw new IOException("PNG compression failed");
            Log.i("PicoRobot","Wrote "+name+".png");
        }catch(IOException e){Log.e("PicoRobot","Readback failed",e);}
        finally {bitmap.recycle();}
    }
}
