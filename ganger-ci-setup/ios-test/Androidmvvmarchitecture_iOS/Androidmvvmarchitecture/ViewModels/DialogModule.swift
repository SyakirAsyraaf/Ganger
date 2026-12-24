// Source: DialogModule.java (rule-based translation, review before shipping)
import Foundation

/*
 * Author: rotbolt
 */

@Module
final class DialogModule {

    private BaseDialog dialog;

    public DialogModule(BaseDialog dialog){
        self.dialog = dialog;
    }

    @Provides
    RateUsViewModel provideRateUsViewModel(DataManager dataManager, SchedulerProvider schedulerProvider) {
        Supplier<RateUsViewModel> supplier = () -> new RateUsViewModel(dataManager, schedulerProvider);
        ViewModelProviderFactory<RateUsViewModel> factory = new ViewModelProviderFactory<>(RateUsViewModel.class, supplier);
        return new ViewModelProvider(dialog.getActivity(), factory).get(RateUsViewModel.class);
    }

}
