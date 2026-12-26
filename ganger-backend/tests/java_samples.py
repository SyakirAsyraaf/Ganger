ACTIVITY_SCOPE = '''package com.mindorks.framework.mvvm.di;

import java.lang.annotation.Retention;
import javax.inject.Scope;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

/** scope */
@Scope
@Retention(RUNTIME)
public @interface ActivityScope {
}
'''
APP_CONSTANTS = '''package com.x.utils;

public final class AppConstants {
    public static final int API_STATUS_CODE_LOCAL_ERROR = 0;
    public static final String DB_NAME = "mindorks_mvvm.db"; // db
    public static final long NULL_INDEX = -1L;
    public static final String PREF_NAME = "mindorks_pref";
    public static final String TIMESTAMP_FORMAT = "yyyyMMdd_HHmmss";
    public static final float RATIO = 1.5f;

    private AppConstants() {
        // This utility class is not publicly instantiable
    }
}
'''
VIEW_UTILS = '''package com.x.utils;
import android.content.res.Resources;

public final class ViewUtils {
    private ViewUtils() { }

    public static float dpToPx(float dp) {
        return dp * Resources.getSystem().getDisplayMetrics().density;
    }

    public static int pxToDp(float px) {
        return (int) (px / (Resources.getSystem().getDisplayMetrics().densityDpi / 160f));
    }

    public static int clamp(int v, int max) {
        if (v > max) {
            return max;
        }
        return v;
    }
}
'''
OPTION = '''package com.x.data.model.db;

@Entity(tableName = "options")
public class Option {
    @ColumnInfo(name = "created_at")
    public String createdAt;
    @PrimaryKey(autoGenerate = true)
    public Long id;
    @ColumnInfo(name = "is_correct")
    public boolean isCorrect;
    @ColumnInfo(name = "option_text")
    public String optionText;
    @ColumnInfo(name = "question_id")
    public Long questionId;
    @ColumnInfo(name = "updated_at")
    public String updatedAt;
}
'''
APP_DATABASE = '''package com.x.data.local.db;

@Database(entities = {User.class, Option.class}, exportSchema = false, version = 1)
public abstract class AppDatabase extends RoomDatabase {
    public abstract UserDao userDao();
    public abstract OptionDao optionDao();
}
'''
DATA_MANAGER = '''package com.x.data;

public interface DataManager {
    Observable<Boolean> seedDatabaseOptions();
    Single<List<Option>> getOptionsForQuestionId(Long questionId);
    void setAccessToken(String accessToken);
    String getAccessToken();
}
'''
APP_DATA_MANAGER = '''package com.x.data;

@Singleton
public class AppDataManager implements DataManager {
    private final ApiHelper mApiHelper;
    private final DbHelper mDbHelper;
    private final PreferencesHelper mPreferencesHelper;
    private final Context mContext;

    @Inject
    public AppDataManager(Context context, DbHelper dbHelper, PreferencesHelper preferencesHelper, ApiHelper apiHelper) {
        mContext = context;
        mDbHelper = dbHelper;
        mPreferencesHelper = preferencesHelper;
        mApiHelper = apiHelper;
    }

    @Override
    public String getAccessToken() {
        return mPreferencesHelper.getAccessToken();
    }

    @Override
    public void setAccessToken(String accessToken) {
        mPreferencesHelper.setAccessToken(accessToken);
        mApiHelper.getApiHeader().getProtectedApiHeader().setAccessToken(accessToken);
    }

    @Override
    public Single<List<Option>> getOptionsForQuestionId(Long questionId) {
        return mDbHelper.getOptionsForQuestionId(questionId);
    }

    public boolean isReady(int count) {
        if (count > 3 && mDbHelper != null) {
            return true;
        }
        return false;
    }
}
'''
SAMPLES = {k: v for k, v in dict(ACTIVITY_SCOPE=ACTIVITY_SCOPE, APP_CONSTANTS=APP_CONSTANTS, VIEW_UTILS=VIEW_UTILS, OPTION=OPTION,
           APP_DATABASE=APP_DATABASE, DATA_MANAGER=DATA_MANAGER, APP_DATA_MANAGER=APP_DATA_MANAGER).items()}
